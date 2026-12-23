"""Tests for the authoritative MCP tool instructions."""

from semantic_scholar_mcp import server
from semantic_scholar_mcp.instruction_loader import format_next_steps


async def test_registered_descriptions_contain_yaml_next_steps_once() -> None:
    """Each instructed MCP tool exposes its YAML guidance exactly once."""
    registered_tools = {tool.name: tool for tool in await server.mcp.list_tools()}
    assert set(server.TOOL_INSTRUCTIONS) <= set(registered_tools)

    for tool_name, instruction in server.TOOL_INSTRUCTIONS.items():
        description = registered_tools[tool_name].description or ""
        expected = format_next_steps(instruction.get("next_steps", []))

        assert description.count("Next Steps:") == 1, tool_name
        assert expected in description, tool_name
