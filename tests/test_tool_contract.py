"""What every tool promises to the AI agent that calls it.

An agent cannot see the request behind an answer. If a condition is dropped, the
answer still looks valid. So a tool either honors everything it is given, or
refuses at once and says why. The tests read the arguments from the tools
themselves, so a new argument is covered as soon as it is added.
"""

import asyncio
import json
import re
from pathlib import Path

import httpx
import pytest
from mcp.server.fastmcp.exceptions import ToolError

from core.exceptions import NotFoundError
from semantic_scholar_mcp import pdf_processor, server

SPECS = Path(__file__).parent.parent / "docs" / "api-specifications"
TOOLS = {tool.name: tool.inputSchema for tool in asyncio.run(server.mcp.list_tools())}

# One valid call for each tool that talks to Semantic Scholar.
CALLS = {
    "search_papers": {"query": "eye tracking"},
    "get_paper": {"paper_id": "p1"},
    "get_paper_citations": {"paper_id": "p1"},
    "get_paper_references": {"paper_id": "p1"},
    "get_paper_authors": {"paper_id": "p1"},
    "get_author": {"author_id": "1"},
    "get_author_papers": {"author_id": "1"},
    "search_authors": {"query": "Turing"},
    "get_recommendations_for_paper": {"paper_id": "p1"},
    "batch_get_papers": {"paper_ids": ["p1"]},
    "bulk_search_papers": {"query": "eye tracking"},
    "search_papers_match": {"title": "Attention is all you need"},
    "autocomplete_query": {"query": "eye"},
    "search_snippets": {"query": "eye tracking"},
    "batch_get_authors": {"author_ids": ["1"]},
    "get_recommendations_batch": {"positive_paper_ids": ["p1"]},
    "get_dataset_releases": {},
    "get_dataset_info": {"release_id": "2026-01-06"},
    "get_dataset_download_links": {
        "release_id": "2026-01-06",
        "dataset_name": "papers",
    },
    "get_paper_fulltext": {"paper_id": "p1"},
    "get_paper_with_embeddings": {"paper_id": "p1"},
    "search_papers_with_embeddings": {"query": "eye tracking"},
    "get_incremental_dataset_updates": {
        "start_release_id": "2026-01-06",
        "end_release_id": "2026-02-03",
        "dataset_name": "papers",
    },
}
LOCAL_TOOLS = {
    "check_api_key_status",
    "write_memory",
    "read_memory",
    "list_memories",
    "delete_memory",
    "edit_memory",
    "create_project",
    "activate_project",
    "list_projects",
    "get_current_config",
}

# A value that differs from the default of each optional argument.
OTHER_VALUES = {
    "limit": 7,
    "offset": 5,
    "year": 2026,
    "year_range": "2020-2021",
    "fields": ["year"],
    "fields_of_study": ["Psychology"],
    "publication_types": ["Review"],
    "venue": "ICSE",
    "min_citation_count": 9,
    "open_access_pdf": True,
    "sort": "citationCount:desc",
    "include_citations": True,
    "include_references": True,
    "negative_paper_ids": ["p2"],
    "embedding_type": "specter_v1",
    "output_mode": "markdown",
    "include_images": True,
    "max_pages": 3,
    "force_refresh": True,
    "start_line": 1,
    "end_line": 9,
    "search_pattern": "BLEU",
    "context_lines_before": 2,
    "context_lines_after": 2,
}
OPTIONAL_ARGUMENTS = [
    (tool, argument)
    for tool, call in CALLS.items()
    for argument in TOOLS[tool].get("properties", {})
    if argument not in call
]


class Outside:
    """Stand in for the network and the clock, and record how they are used."""

    def __init__(self):
        self.requests = []
        self.waits = []
        self.status = 200

    async def answer(self, _client, request, **_kwargs):
        self.requests.append((request.method, str(request.url), request.content))
        body = {"paperId": "p1", "title": "T", "authorId": "1", "name": "N"}
        return httpx.Response(self.status, json=body, request=request)

    async def convert_pdf(self, **kwargs):
        self.requests.append(
            {k: v for k, v in kwargs.items() if k not in {"client", "app_config"}}
        )
        raise NotFoundError("No PDF in this test")

    async def sleep(self, delay, *_args):
        self.waits.append(delay)


@pytest.fixture
async def outside(monkeypatch, tmp_path):
    """Start the server with nothing real outside of it."""
    outside = Outside()

    async def send(client, request, **kwargs):
        return await outside.answer(client, request, **kwargs)

    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(httpx.AsyncClient, "send", send)
    monkeypatch.setattr(pdf_processor, "get_paper_fulltext", outside.convert_pdf)
    monkeypatch.setattr(asyncio, "sleep", outside.sleep)
    await server.initialize_server()
    return outside


async def call(tool, **arguments):
    """Call a tool the way an MCP client does and return its text."""
    result = await server.mcp.call_tool(tool, arguments)
    content = result[0] if isinstance(result, tuple) else result
    return content[0].text


def documented_parameters(url):
    """Return the query parameters the official API documents for a URL."""
    matches = []
    for file in SPECS.glob("*.json"):
        api = json.loads(file.read_text(encoding="utf-8"))
        for path, item in api["paths"].items():
            pattern = re.sub(r"\{[^}]+\}", "[^/]+", api["basePath"] + path)
            if re.fullmatch(pattern, url.path):
                names = {
                    parameter["name"]
                    for parameter in item.get("parameters", [])
                    if parameter["in"] == "query"
                }
                matches.append((path.count("{"), names))
    assert matches, f"{url.path} is not in the official API"
    return min(matches, key=lambda match: match[0])[1]


def test_every_tool_is_covered():
    assert set(CALLS) | LOCAL_TOOLS == set(TOOLS)


@pytest.mark.parametrize(("tool", "argument"), OPTIONAL_ARGUMENTS)
async def test_every_argument_changes_the_request(outside, tool, argument):
    await call(tool, **CALLS[tool])
    plain = list(outside.requests)
    outside.requests.clear()

    await call(tool, **CALLS[tool], **{argument: OTHER_VALUES[argument]})

    assert outside.requests, "answered without asking for the new condition"
    assert outside.requests != plain, "the condition was dropped"


@pytest.mark.parametrize("tool", [t for t in CALLS if t != "get_paper_fulltext"])
async def test_the_api_documents_everything_that_is_sent(outside, tool):
    optional = {a: OTHER_VALUES[a] for t, a in OPTIONAL_ARGUMENTS if t == tool}
    await call(tool, **CALLS[tool], **optional)

    assert outside.requests
    for _method, url, _content in outside.requests:
        sent = httpx.URL(url)
        assert set(sent.params) <= documented_parameters(sent)


@pytest.mark.parametrize("tool", TOOLS)
async def test_unknown_argument_is_refused(outside, tool):
    with pytest.raises(ToolError, match="no_such_option"):
        await call(tool, **CALLS.get(tool, {}), no_such_option=1)

    assert not outside.requests


async def test_same_request_is_answered_from_cache(outside):
    first = await call("search_papers", query="eye tracking", year=2026)
    second = await call("search_papers", query="eye tracking", year=2026)

    assert first == second
    assert len(outside.requests) == 1


async def test_wrong_argument_is_refused_at_once_with_the_reason(outside):
    answer = json.loads(await call("search_papers", query=" "))

    assert "cannot be empty" in answer["error"]["message"]
    assert not outside.requests
    assert not outside.waits


async def test_missing_paper_is_asked_for_once(outside):
    outside.status = 404
    answer = json.loads(await call("get_paper", paper_id="p1"))

    assert "not found" in answer["error"]["message"]
    assert len(outside.requests) == 1
    assert not outside.waits


async def test_only_the_client_retries_a_busy_api(outside):
    outside.status = 429
    answer = json.loads(await call("get_paper", paper_id="p1"))

    assert "Rate limit" in answer["error"]["message"]
    assert len(outside.requests) == 1 + server.config.retry.max_attempts


@pytest.mark.parametrize(
    "part", [{"start_line": 0, "end_line": 30}, {"search_pattern": "BLEU"}]
)
async def test_part_of_the_fulltext_is_returned_as_markdown(outside, part):
    await call("get_paper_fulltext", paper_id="p1", **part)

    assert outside.requests[0]["output_mode"] == "markdown"


async def test_part_of_the_fulltext_cannot_be_cut_from_chunks(outside):
    answer = json.loads(
        await call(
            "get_paper_fulltext",
            paper_id="p1",
            output_mode="chunks",
            search_pattern="BLEU",
        )
    )

    assert "markdown" in answer["error"]["message"]
    assert not outside.requests
