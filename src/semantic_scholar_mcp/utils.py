"""Utility functions for Semantic Scholar MCP Server."""

import re
from typing import Any

from .models import PublicationType


def format_success_response(data: Any) -> dict[str, Any]:
    """Format successful MCP response."""
    return {
        "success": True,
        "data": data,
    }


def format_error_response(
    error: Exception, error_type: str = "error"
) -> dict[str, Any]:
    """Format error MCP response."""
    return {
        "success": False,
        "error": {
            "type": error_type,
            "message": str(error),
        },
    }


def format_paginated_response(
    items: list[Any],
    total: int,
    offset: int,
    limit: int,
    has_more: bool | None = None,
) -> dict[str, Any]:
    """Format paginated response."""
    if has_more is None:
        has_more = (offset + limit) < total

    return {
        "items": items,
        "total": total,
        "offset": offset,
        "limit": limit,
        "has_more": has_more,
    }


def extract_field_value(field_obj: Any) -> Any:
    """Extract actual value from Pydantic Field object or return value itself.

    This utility handles the case where MCP tools receive Pydantic Field
    descriptors instead of actual values. It attempts to extract the real
    value from various Field object types.

    Args:
        field_obj: Either a simple value or a Pydantic Field object

    Returns:
        The actual value extracted from Field object, or the input if already a value

    Examples:
        >>> extract_field_value("simple string")
        'simple string'
        >>> extract_field_value(Field(default=["item1"]))
        ['item1']
        >>> extract_field_value(None)
        None
    """
    # If it's already a simple value, return it
    if isinstance(field_obj, str | int | float | bool | list | dict | type(None)):
        return field_obj

    # Check for various Field object attributes
    if hasattr(field_obj, "default"):
        return field_obj.default
    if hasattr(field_obj, "value"):
        return field_obj.value
    if hasattr(field_obj, "__value__"):
        return field_obj.__value__

    # If it's a FieldInfo object from Pydantic
    if hasattr(field_obj, "__class__") and field_obj.__class__.__name__ == "FieldInfo":
        if hasattr(field_obj, "default"):
            return field_obj.default

    # Fallback - return the object itself
    return field_obj


def validate_batch_size(ids: list[str], max_size: int = 500) -> None:
    """Validate that batch size does not exceed API limits.

    Args:
        ids: List of IDs to validate
        max_size: Maximum allowed batch size (default: 500)

    Raises:
        ValueError: If batch size exceeds maximum

    Examples:
        >>> validate_batch_size(['id1', 'id2'])  # OK
        >>> validate_batch_size(['id'] * 501)  # Raises ValueError
    """
    if len(ids) > max_size:
        raise ValueError(f"Too many IDs: {len(ids)}, maximum allowed: {max_size}")


def validate_publication_types(publication_types: list[str]) -> list[PublicationType]:
    """Validate and convert publication type strings to enum values.

    Args:
        publication_types: List of publication type strings

    Returns:
        List of valid PublicationType enum values (invalid types are skipped)

    Examples:
        >>> validate_publication_types(['JournalArticle', 'Conference'])
        [PublicationType.JOURNAL_ARTICLE, PublicationType.CONFERENCE]
        >>> validate_publication_types(['Invalid'])
        []
    """
    if not publication_types:
        return []

    valid_types = []
    for pt in publication_types:
        try:
            valid_types.append(PublicationType(pt))
        except ValueError:
            # Skip invalid publication types silently
            continue

    return valid_types


def _answer_name(name: str) -> str:
    """Translate a field name of the API into the key that answers use.

    Callers ask for citationCount, and answers say citation_count. The names of
    external IDs, such as DOI, start with a capital letter and stay the same.
    """
    if name[:1].isupper():
        return name
    return re.sub(r"(?<=[a-z0-9])(?=[A-Z])", "_", name).lower()


def _read(data: Any, name: str) -> Any:
    """Read one field, from every item when the data is a list."""
    if isinstance(data, list):
        return [_read(item, name) for item in data]
    return data.get(name) if data else None


def apply_field_selection(
    data: dict[str, Any], fields: list[str] | None
) -> dict[str, Any]:
    """Keep the requested fields of an answer.

    Ensures every requested field is in the result, and is None when the paper has
    no value for it. A nested field such as authors.name keeps the levels above it.

    Args:
        data: The complete answer
        fields: Names that the API uses (None means all fields)
    """
    if not fields:
        return data

    # The API always returns the ID, and an answer without it names no paper.
    result = {"paper_id": data["paper_id"]} if "paper_id" in data else {}

    for field in fields:
        if any(field.startswith(f"{other}.") for other in fields):
            continue  # The field above it is requested as a whole.

        *above, last = [_answer_name(part) for part in field.split(".")]
        value: Any = data
        level = result
        for name in above:
            value = _read(value, name)
            level = level.setdefault(name, {})
        level[last] = _read(value, last)

    return result
