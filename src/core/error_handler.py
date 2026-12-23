"""Comprehensive error handler for MCP operations."""

import asyncio
import json
import uuid
from collections.abc import Callable
from functools import wraps
from inspect import isawaitable
from typing import Any, TypeVar, cast

from .exceptions import (
    MCPResourceError,
    MCPToolError,
    SemanticScholarMCPError,
    create_error_response,
)
from .logging import (
    correlation_id_var,
    execution_id_var,
    get_logger,
    mcp_operation_var,
    request_id_var,
    tool_name_var,
)

T = TypeVar("T")

logger = get_logger(__name__)


class MCPErrorHandler:
    """Comprehensive error handler for MCP operations."""

    def __init__(self) -> None:
        """Initialize MCP error handler."""
        self.error_metrics = {
            "total_errors": 0,
            "errors_by_type": {},
            "recovery_attempts": 0,
            "recovery_successes": 0,
        }

    def _update_metrics(
        self,
        error: Exception,
        recovery_attempted: bool = False,
        recovery_success: bool = False,
    ):
        """Update error metrics.

        Args:
            error: Exception that occurred
            recovery_attempted: Whether recovery was attempted
            recovery_success: Whether recovery was successful
        """
        self.error_metrics["total_errors"] += 1
        error_type = type(error).__name__
        self.error_metrics["errors_by_type"][error_type] = (
            self.error_metrics["errors_by_type"].get(error_type, 0) + 1
        )

        if recovery_attempted:
            self.error_metrics["recovery_attempts"] += 1
            if recovery_success:
                self.error_metrics["recovery_successes"] += 1

    def get_metrics(self) -> dict[str, Any]:
        """Get current error metrics.

        Returns:
            Dictionary of error metrics
        """
        return self.error_metrics.copy()

    async def handle_mcp_tool_error(
        self,
        error: Exception,
        tool_name: str,
        arguments: dict[str, Any],
        context: dict[str, Any] | None = None,
    ) -> str:
        """Handle MCP tool execution errors.

        Args:
            error: Exception that occurred
            tool_name: Name of the tool
            arguments: Tool arguments
            context: Additional context

        Returns:
            Error response dictionary
        """
        execution_id = str(uuid.uuid4())
        error_context = {
            "tool_name": tool_name,
            "arguments": arguments,
            "execution_id": execution_id,
            **(context or {}),
        }

        # Set context variables
        tool_name_var.set(tool_name)
        execution_id_var.set(execution_id)
        mcp_operation_var.set("tool_execution")

        # Log error with context
        logger.log_error_with_context(
            error,
            context=error_context,
            error_id=execution_id,
            recovery_actions=["retry", "fallback", "circuit_breaker"],
        )

        # Wrap exception if needed
        if not isinstance(error, SemanticScholarMCPError):
            mcp_error = MCPToolError(
                message=str(error),
                tool_name=tool_name,
                arguments=arguments,
                execution_id=execution_id,
                inner_exception=error,
            )
        else:
            mcp_error = error

        # Update metrics
        self._update_metrics(mcp_error)

        # Create error response
        response = create_error_response(mcp_error, include_internal_details=False)

        # Add success flag
        response["success"] = False

        # Return as JSON string for Serena-style MCP tools
        return json.dumps(response, ensure_ascii=False, indent=2)

    async def handle_mcp_resource_error(
        self,
        error: Exception,
        resource_uri: str,
        resource_type: str | None = None,
        context: dict[str, Any] | None = None,
    ) -> str:
        """Handle MCP resource errors.

        Args:
            error: Exception that occurred
            resource_uri: URI of the resource
            resource_type: Type of resource
            context: Additional context

        Returns:
            Error response dictionary
        """
        error_context = {
            "resource_uri": resource_uri,
            "resource_type": resource_type,
            **(context or {}),
        }

        # Set context variables
        mcp_operation_var.set("resource_access")

        # Log error with context
        logger.log_error_with_context(
            error,
            context=error_context,
            recovery_actions=["retry", "alternate_resource"],
        )

        # Wrap exception if needed
        if not isinstance(error, SemanticScholarMCPError):
            mcp_error = MCPResourceError(
                message=str(error),
                resource_uri=resource_uri,
                resource_type=resource_type,
                inner_exception=error,
            )
        else:
            mcp_error = error

        # Update metrics
        self._update_metrics(mcp_error)

        # Return as JSON string for Serena-style MCP tools
        response = create_error_response(mcp_error, include_internal_details=False)
        response["success"] = False
        return json.dumps(response, ensure_ascii=False, indent=2)


def mcp_error_handler(
    error_handler: MCPErrorHandler | None = None,
    tool_name: str | None = None,
):
    """Return a failure to the caller as an answer that says why.

    The tool runs once. SemanticScholarClient already repeats the requests that
    are worth repeating, and a second layer would multiply them.

    Args:
        error_handler: Error handler instance
        tool_name: Name of the tool (auto-detected if not provided)

    Returns:
        Decorated function
    """

    def decorator(func: Callable[..., T]) -> Callable[..., T]:
        handler = error_handler or MCPErrorHandler()
        actual_tool_name = tool_name or func.__name__

        @wraps(func)
        async def async_wrapper(*args, **kwargs) -> T:
            # Generate execution context
            execution_id = str(uuid.uuid4())
            correlation_id = correlation_id_var.get() or str(uuid.uuid4())
            request_id = request_id_var.get() or str(uuid.uuid4())

            # Set context variables
            correlation_id_var.set(correlation_id)
            request_id_var.set(request_id)
            execution_id_var.set(execution_id)
            tool_name_var.set(actual_tool_name)
            mcp_operation_var.set("tool_execution")

            try:
                result = func(*args, **kwargs)
                if isawaitable(result):
                    result = await result

                # Log successful execution
                logger.info(f"Tool {actual_tool_name} executed successfully")

                return result

            except Exception as error:
                # Handle the error and return JSON string
                error_result = await handler.handle_mcp_tool_error(
                    error=error,
                    tool_name=actual_tool_name,
                    arguments={"args": args, "kwargs": kwargs},
                    context={
                        "execution_id": execution_id,
                        "correlation_id": correlation_id,
                        "request_id": request_id,
                    },
                )
                return cast(T, error_result)

        @wraps(func)
        def sync_wrapper(*args, **kwargs) -> T:
            # For synchronous functions, run the async wrapper
            return asyncio.run(async_wrapper(*args, **kwargs))

        # Return appropriate wrapper based on function type
        if asyncio.iscoroutinefunction(func):
            return async_wrapper
        return sync_wrapper

    return decorator


# Global error handler instance
_global_error_handler: MCPErrorHandler | None = None


def set_global_error_handler(handler: MCPErrorHandler) -> None:
    """Set global error handler instance.

    Args:
        handler: Error handler instance to set globally
    """
    global _global_error_handler
    _global_error_handler = handler


def get_global_error_handler() -> MCPErrorHandler | None:
    """Get global error handler instance.

    Returns:
        Global error handler instance or None if not set
    """
    return _global_error_handler
