"""Start the built package the way an MCP client does, and call it once.

The other tests run inside the project environment, where uv.lock picks the
versions. Users get the newest versions that pyproject.toml allows, so run this
against the built package, outside of the project:

    uv build
    uv run --isolated --no-project --with dist/*.whl tests/smoke_test.py
"""

import asyncio

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


async def main() -> None:
    server = StdioServerParameters(command="semantic-scholar-mcp")
    async with stdio_client(server) as streams, ClientSession(*streams) as session:
        await session.initialize()
        tools = (await session.list_tools()).tools
        assert len(tools) > 1, "The server offers no tools."

        answer = await session.call_tool("search_papers", {"query": "x", "colour": 1})
        assert answer.isError, "The server accepted an unknown argument."
        assert "colour" in answer.content[0].text

    print(f"The server started and offers {len(tools)} tools.")


if __name__ == "__main__":
    asyncio.run(main())
