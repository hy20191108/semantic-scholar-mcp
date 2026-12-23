"""Essential interfaces for the semantic scholar MCP server.

This module contains only the essential interfaces needed for the application,
replacing the 110+ protocols from abstractions.py and protocols.py.
"""

from abc import ABC, abstractmethod
from typing import Any, Generic, TypeVar

T = TypeVar("T")
K = TypeVar("K")
V = TypeVar("V")


class ILogger(ABC):
    """Logger interface."""

    @abstractmethod
    def debug(self, message: str, **kwargs: Any) -> None:
        """Log debug message."""

    @abstractmethod
    def info(self, message: str, **kwargs: Any) -> None:
        """Log info message."""

    @abstractmethod
    def warning(self, message: str, **kwargs: Any) -> None:
        """Log warning message."""

    @abstractmethod
    def error(self, message: str, **kwargs: Any) -> None:
        """Log error message."""


class IMetricsCollector(ABC):
    """Metrics collection interface."""

    @abstractmethod
    def increment(
        self, name: str, value: float = 1.0, tags: dict[str, str] | None = None
    ) -> None:
        """Increment counter metric."""

    @abstractmethod
    def gauge(
        self, name: str, value: float, tags: dict[str, str] | None = None
    ) -> None:
        """Set gauge metric."""

    @abstractmethod
    def histogram(
        self, name: str, value: float, tags: dict[str, str] | None = None
    ) -> None:
        """Record histogram metric."""


class ICache(Generic[K, V], ABC):
    """Cache interface."""

    @abstractmethod
    def get(self, key: K) -> V | None:
        """Get value from cache."""

    @abstractmethod
    def set(self, key: K, value: V, ttl: int | None = None) -> None:
        """Set value in cache."""

    @abstractmethod
    def delete(self, key: K) -> None:
        """Delete value from cache."""

    @abstractmethod
    def clear(self) -> None:
        """Clear all cache entries."""
