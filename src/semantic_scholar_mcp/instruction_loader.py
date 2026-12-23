"""
Load and inject tool instruction templates from YAML files.

This module provides YAML-based tool instruction loading and automatic
docstring injection, inspired by Serena's architecture.
"""

from functools import lru_cache
from pathlib import Path
from typing import Final, TypedDict

import yaml

from core.logging import get_logger

logger = get_logger(__name__)

# Base directory for instruction templates
INSTRUCTIONS_DIR: Final[Path] = (
    Path(__file__).parent / "resources" / "tool_instructions"
)


class ToolInstruction(TypedDict, total=False):
    """Structure of a tool instruction YAML file."""

    tool_name: str
    category: str
    description: str
    next_steps: list[str]


@lru_cache(maxsize=128)
def load_tool_instruction(tool_name: str, category: str) -> ToolInstruction:
    """
    Load tool instruction from YAML file (with LRU caching).

    Args:
        tool_name: Name of the tool (e.g., 'search_papers')
        category: Category directory (e.g., 'paper', 'author')

    Returns:
        Dictionary containing tool instruction data
    """
    yaml_path = INSTRUCTIONS_DIR / category / f"{tool_name}.yml"

    # Fallback to empty instruction if file not found
    if not yaml_path.exists():
        logger.debug(
            "Instruction YAML not found, using empty",
            tool_name=tool_name,
            category=category,
            path=str(yaml_path),
        )
        return {
            "tool_name": tool_name,
            "category": category,
            "description": "",
            "next_steps": [],
        }

    try:
        with open(yaml_path, encoding="utf-8") as f:
            data: ToolInstruction = yaml.safe_load(f)

        logger.debug(
            "Loaded instruction YAML",
            tool_name=tool_name,
            category=category,
            next_steps_count=len(data.get("next_steps", [])),
        )

        return data

    except Exception as e:
        logger.warning(
            "Failed to load instruction YAML, using empty",
            tool_name=tool_name,
            category=category,
            error=str(e),
        )
        return {
            "tool_name": tool_name,
            "category": category,
            "description": "",
            "next_steps": [],
        }


def format_next_steps(next_steps: list[str]) -> str:
    """
    Format next steps list as docstring-compatible text.

    Args:
        next_steps: List of next step instructions

    Returns:
        Formatted string ready for docstring injection
    """
    if not next_steps:
        return ""

    formatted_lines = ["Next Steps:"]
    for step in next_steps:
        # Add bullet point if not already present
        if not step.strip().startswith("-"):
            formatted_lines.append(f"    - {step.strip()}")
        else:
            formatted_lines.append(f"    {step.strip()}")

    return "\n".join(formatted_lines)


# Backward compatibility: functions for loading all instructions at once
# (used by server.py if needed for validation/debugging)


def load_all_instructions() -> dict[str, ToolInstruction]:
    """
    Load all tool instructions from YAML files.

    Returns:
        Dictionary mapping tool names to instruction data
    """
    all_instructions: dict[str, ToolInstruction] = {}

    # Scan all YAML files in tool_instructions directory
    for yaml_path in INSTRUCTIONS_DIR.rglob("*.yml"):
        category = yaml_path.parent.name
        tool_name = yaml_path.stem

        try:
            instruction = load_tool_instruction(tool_name, category)
            all_instructions[tool_name] = instruction
        except Exception as e:
            logger.warning(
                "Failed to load instruction during bulk load",
                tool_name=tool_name,
                category=category,
                error=str(e),
            )

    logger.info(
        "Loaded all tool instructions",
        total_tools=len(all_instructions),
    )

    return all_instructions


# Markdown-based instruction loading (for backward compatibility with server.py)
# These functions load instruction text from .md template files
