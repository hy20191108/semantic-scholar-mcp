"""Return a failure of a tool as an answer that says why."""

import json
import uuid
from collections.abc import Awaitable, Callable
from functools import wraps
from typing import Any, ParamSpec, TypeVar

from .exceptions import (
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

P = ParamSpec("P")
T = TypeVar("T")

logger = get_logger(__name__)


def tool_error_answer(
    error: Exception, tool_name: str, arguments: dict[str, Any]
) -> str:
    """Log the error and write the answer for the agent.

    Args:
        error: What went wrong
        tool_name: Name of the tool that failed
        arguments: What the tool was called with

    Returns:
        JSON with ``success: false`` and the reason
    """
    execution_id = execution_id_var.get() or str(uuid.uuid4())
    logger.log_error_with_context(
        error,
        context={"tool_name": tool_name, "arguments": arguments},
        error_id=execution_id,
    )

    if not isinstance(error, SemanticScholarMCPError):
        error = MCPToolError(
            message=str(error),
            tool_name=tool_name,
            arguments=arguments,
            execution_id=execution_id,
            inner_exception=error,
        )
    answer = create_error_response(error, include_internal_details=False)
    return json.dumps({**answer, "success": False}, ensure_ascii=False, indent=2)


def mcp_error_handler(
    tool_name: str,
) -> Callable[[Callable[P, Awaitable[T]]], Callable[P, Awaitable[T | str]]]:
    """Return a failure to the caller as an answer that says why.

    The tool runs once. SemanticScholarClient already repeats the requests that
    are worth repeating, and a second layer would multiply them.

    Args:
        tool_name: Name of the tool, for the answer and the log

    Returns:
        Decorator for the function of a tool
    """

    def decorator(
        func: Callable[P, Awaitable[T]],
    ) -> Callable[P, Awaitable[T | str]]:
        @wraps(func)
        async def wrapper(*args: P.args, **kwargs: P.kwargs) -> T | str:
            correlation_id_var.set(correlation_id_var.get() or str(uuid.uuid4()))
            request_id_var.set(request_id_var.get() or str(uuid.uuid4()))
            execution_id_var.set(str(uuid.uuid4()))
            tool_name_var.set(tool_name)
            mcp_operation_var.set("tool_execution")

            try:
                result = await func(*args, **kwargs)
            except Exception as error:
                return tool_error_answer(
                    error, tool_name, {"args": args, "kwargs": kwargs}
                )
            logger.info(f"Tool {tool_name} executed successfully")
            return result

        return wrapper

    return decorator
