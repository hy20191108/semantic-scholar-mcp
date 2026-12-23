# Developer guide

## What happens when an agent calls a tool

```
agent ──call──▶ server.py ──request──▶ api_client.py ──HTTP──▶ Semantic Scholar API
      ◀─JSON──            ◀──models.py──
```

1. `server.py` refuses the call when it holds an argument that the tool does not define.
2. The tool turns the arguments into a request, or refuses a value that the API does not know.
3. `api_client.py` answers from the cache, or waits for the rate limit and sends the request.
4. `models.py` reads the answer, and the tool returns it as JSON under `data`.

An agent cannot see the request that was sent. So a tool honors every argument or says why it
does not, and it answers only what the API returned. `tests/test_tool_contract.py` checks this
for every tool.

## Where things are

| Path | What it holds |
| --- | --- |
| `src/semantic_scholar_mcp/server.py` | The tools, resources and prompts |
| `src/semantic_scholar_mcp/api_client.py` | Requests, rate limit, retries, circuit breaker |
| `src/semantic_scholar_mcp/models.py` | Papers, authors and the other answers of the API |
| `src/semantic_scholar_mcp/pdf_processor.py` | PDF to Markdown |
| `src/semantic_scholar_mcp/agent.py`, `project.py`, `tools/` | Projects and memories |
| `src/semantic_scholar_mcp/resources/tool_instructions/` | The "Next Steps" that follow a tool's description |
| `src/semantic_scholar_mcp/dashboard/` | The [dashboard](DASHBOARD.md) |
| `src/core/` | Settings, errors, logging and the cache |
| `docs/api-specifications/` | The API as Semantic Scholar documents it |

## Set up and check

```bash
uv sync
./scripts/quality_checks.sh
```

The script formats the code and runs ruff, mypy and the tests. To try the tools by hand, open
the MCP Inspector:

```bash
npx @modelcontextprotocol/inspector uv run semantic-scholar-mcp
```

Users get the newest dependencies that `pyproject.toml` allows, not those of `uv.lock`. Start
the built package the way they do:

```bash
uv build
uv run --isolated --no-project --with dist/*.whl tests/smoke_test.py
```

## Add a tool

1. Find the endpoint in `docs/api-specifications/`.
2. Add an example of a call to `CALLS` in `tests/test_tool_contract.py`, and watch it fail.
3. Add the request to `api_client.py`.
4. Add a function with `@tool` to `server.py`. The agent reads its docstring and the types of
   its arguments, so list the values that the API knows with `Literal`.
5. Say what the agent can do next in `resources/tool_instructions/`.
6. Describe the change in `CHANGELOG.md` under `[Unreleased]`.

[How to release a version](RELEASE_PROCESS.md)
