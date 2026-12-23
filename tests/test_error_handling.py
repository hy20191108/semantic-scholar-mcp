"""Comprehensive tests for error handling and logging systems."""

import asyncio
import json

from core.error_handler import mcp_error_handler, tool_error_answer
from core.exceptions import (
    APIError,
    CircuitBreakerError,
    ErrorCode,
    MCPToolError,
    RateLimitError,
    SemanticScholarMCPError,
    ValidationError,
    create_error_response,
    wrap_exception,
)


class TestCustomExceptions:
    """Test custom exception classes."""

    def test_base_exception_creation(self):
        """Test base exception creation and serialization."""
        error = SemanticScholarMCPError(
            message="Test error",
            error_code=ErrorCode.VALIDATION_ERROR,
            details={"field": "test_field", "value": "invalid"},
            include_stack_trace=True,
        )

        assert error.message == "Test error"
        assert error.error_code == ErrorCode.VALIDATION_ERROR
        assert error.details["field"] == "test_field"
        assert "stack_trace" in error.details

        # Test serialization
        error_dict = error.to_dict()
        assert error_dict["error"]["code"] == "E2000"
        assert error_dict["error"]["message"] == "Test error"
        assert error_dict["error"]["type"] == "SemanticScholarMCPError"

    def test_validation_error(self):
        """Test ValidationError creation."""
        error = ValidationError(
            message="Invalid input",
            field="query",
            value="",
            validation_errors=[{"field": "query", "error": "required"}],
        )

        assert error.error_code == ErrorCode.VALIDATION_ERROR
        assert error.details["field"] == "query"
        assert error.details["value"] == ""
        assert len(error.details["validation_errors"]) == 1

    def test_api_error(self):
        """Test APIError creation."""
        error = APIError(
            message="API request failed",
            status_code=404,
            response_body='{"error": "Not found"}',
            request_id="test-123",
        )

        assert error.error_code == ErrorCode.API_ERROR
        assert error.details["status_code"] == 404
        assert error.details["response_body"] == '{"error": "Not found"}'
        assert error.details["request_id"] == "test-123"

    def test_rate_limit_error(self):
        """Test RateLimitError creation."""
        error = RateLimitError(
            message="Rate limit exceeded",
            retry_after=60,
            limit=100,
            remaining=0,
        )

        assert error.error_code == ErrorCode.RATE_LIMIT_EXCEEDED
        assert error.details["retry_after"] == 60
        assert error.details["limit"] == 100
        assert error.details["remaining"] == 0

    def test_circuit_breaker_error(self):
        """Test CircuitBreakerError creation."""
        error = CircuitBreakerError(
            message="Circuit breaker is open",
            failure_count=5,
            failure_threshold=5,
            reset_timeout=60.0,
        )

        assert error.error_code == ErrorCode.SERVICE_UNAVAILABLE
        assert error.details["failure_count"] == 5
        assert error.details["failure_threshold"] == 5
        assert error.details["reset_timeout"] == 60.0

    def test_mcp_tool_error(self):
        """Test MCPToolError creation."""
        error = MCPToolError(
            message="Tool execution failed",
            tool_name="search_papers",
            arguments={"query": "test", "limit": 10},
            execution_id="exec-123",
        )

        assert error.error_code == ErrorCode.INTERNAL_ERROR
        assert error.details["tool_name"] == "search_papers"
        assert error.details["arguments"] == {"query": "test", "limit": 10}
        assert error.details["execution_id"] == "exec-123"

    def test_wrap_exception(self):
        """Test exception wrapping functionality."""
        original = ValueError("Original error")
        wrapped = wrap_exception(
            original,
            context={"operation": "test"},
            error_code=ErrorCode.VALIDATION_ERROR,
        )

        assert isinstance(wrapped, SemanticScholarMCPError)
        assert wrapped.error_code == ErrorCode.VALIDATION_ERROR
        assert wrapped.inner_exception == original
        assert wrapped.details["operation"] == "test"
        assert wrapped.details["original_exception"] == "ValueError"

    def test_create_error_response(self):
        """Test error response creation."""
        error = ValidationError("Test error", field="test")
        response = create_error_response(error, include_internal_details=True)

        assert "error" in response
        assert response["error"]["code"] == "E2000"
        assert response["error"]["message"] == "Test error"

        # Test without internal details
        response_clean = create_error_response(error, include_internal_details=False)
        assert "error" in response_clean


class TestToolErrorAnswer:
    """A failure reaches the agent as an answer that says why."""

    def test_unexpected_error_is_reported_as_an_internal_error(self):
        """An error of another library gets the code for internal errors."""
        answer = json.loads(
            tool_error_answer(ValueError("Test error"), "test_tool", {"param": "value"})
        )

        assert answer["success"] is False
        assert answer["error"]["code"] == ErrorCode.INTERNAL_ERROR.value
        assert answer["error"]["message"] == "Test error"

    def test_error_of_the_server_keeps_its_own_code(self):
        """An error that already has a code is not wrapped again."""
        error = RateLimitError("Slow down", retry_after=60)

        answer = json.loads(tool_error_answer(error, "search_papers", {}))

        assert answer["success"] is False
        assert answer["error"]["code"] == ErrorCode.RATE_LIMIT_EXCEEDED.value
        assert answer["error"]["type"] == "RateLimitError"

    def test_first_cause_is_reported(self):
        """The answer names the error that the server wrapped."""
        error = MCPToolError(
            "Tool error",
            tool_name="test_tool",
            inner_exception=ValueError("Original error"),
        )

        answer = json.loads(tool_error_answer(error, "test_tool", {}))

        assert answer["error"]["inner_error"] == {
            "type": "ValueError",
            "message": "Original error",
        }


class TestErrorHandlerDecorator:
    """The decorator passes a result through and answers a failure."""

    async def test_result_is_passed_through(self):
        """A tool that succeeds returns what it returned."""

        @mcp_error_handler(tool_name="test_tool")
        async def successful_function(value: int) -> int:
            return value * 2

        assert await successful_function(5) == 10

    async def test_failures_at_the_same_time_do_not_mix(self):
        """Each answer carries the reason of its own call."""

        @mcp_error_handler(tool_name="test_tool")
        async def failing_function(number: int):
            await asyncio.sleep(0)
            raise ValueError(f"Error {number}")

        answers = await asyncio.gather(*(failing_function(i) for i in range(5)))

        assert [json.loads(answer)["error"]["message"] for answer in answers] == [
            f"Error {i}" for i in range(5)
        ]
