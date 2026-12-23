"""What every tool promises to the AI agent that calls it.

An agent cannot see the request behind an answer. If a condition is dropped, or a
value is made up, the answer still looks valid. So a tool either honors everything
it is given, or refuses at once and says why. Its answer says what the API said and
nothing more. The tests read the arguments from the tools themselves, so a new
argument is covered as soon as it is added.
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
from semantic_scholar_mcp.dashboard import DashboardStats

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


# What the API says, and the only things an answer may say.
PAPER = {"paperId": "p1", "title": "T", "authors": [{"authorId": "1", "name": "N"}]}
AUTHOR = {"authorId": "1", "name": "N"}
ANSWERED_AUTHOR = {"author_id": "1", "name": "N"}
ANSWERED_PAPER = {"paper_id": "p1", "title": "T", "authors": [ANSWERED_AUTHOR]}
PAPER_ANSWERS = {
    "search_papers": {"data": [PAPER]},
    "get_paper": PAPER,
    "get_paper_citations": {"data": [{"citingPaper": PAPER}]},
    "get_paper_references": {"data": [{"citedPaper": PAPER}]},
    "get_author_papers": {"data": [PAPER]},
    "get_recommendations_for_paper": {"recommendedPapers": [PAPER]},
    "get_recommendations_batch": {"recommendedPapers": [PAPER]},
    "batch_get_papers": [PAPER],
    "bulk_search_papers": {"data": [PAPER]},
    "search_papers_match": {"data": [PAPER]},
    "get_paper_with_embeddings": PAPER,
    "search_papers_with_embeddings": {"data": [PAPER]},
}
AUTHOR_ANSWERS = {
    "get_paper_authors": {"data": [AUTHOR]},
    "get_author": AUTHOR,
    "search_authors": {"data": [AUTHOR]},
    "batch_get_authors": [AUTHOR],
}


class Outside:
    """Stand in for the network and the clock, and record how they are used."""

    def __init__(self):
        self.requests = []
        self.waits = []
        self.status = 200
        self.body = {"paperId": "p1", "title": "T", "authorId": "1", "name": "N"}

    async def answer(self, _client, request, **_kwargs):
        self.requests.append((request.method, str(request.url), request.content))
        return httpx.Response(self.status, json=self.body, request=request)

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


def documented_values(parameter):
    """Return the values the official API lists for a parameter of a search."""
    api = json.loads((SPECS / "semantic-scholar-graph-v1.json").read_text("utf-8"))
    (description,) = [
        item["description"]
        for item in api["paths"]["/paper/search"]["parameters"]
        if item["name"] == parameter
    ]
    return re.findall(r"<li>(?:<code>)?([^<]+)", description)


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


LISTED_VALUES = {
    "fields_of_study": "fieldsOfStudy",
    "publication_types": "publicationTypes",
}


@pytest.mark.parametrize(
    ("tool", "argument"),
    [pair for pair in OPTIONAL_ARGUMENTS if pair[1] in LISTED_VALUES],
)
async def test_only_documented_values_are_accepted(outside, tool, argument):
    # For "computer science" or "Thesis" the API finds no papers and does not say why.
    documented = documented_values(LISTED_VALUES[argument])

    for value in documented:
        await call(tool, **CALLS[tool], **{argument: [value]})
    assert len(outside.requests) == len(documented)

    with pytest.raises(ToolError, match=documented[0]):
        await call(tool, **CALLS[tool], **{argument: [documented[0].lower()]})
    assert len(outside.requests) == len(documented)


async def test_refused_requests_say_why_and_do_not_block_the_next_one(outside):
    outside.status = 400
    outside.body = {"error": "Unrecognized or unsupported fields: [nosuch]"}
    for _ in range(10):
        answer = json.loads(await call("get_paper", paper_id="p1", fields=["nosuch"]))
        assert "unsupported fields: [nosuch]" in answer["error"]["message"]

    outside.status = 200
    outside.body = {"paperId": "p1", "title": "T"}
    answer = json.loads(await call("get_paper", paper_id="p1"))
    assert "error" not in answer


@pytest.mark.parametrize(
    ("fields", "answered"),
    [
        (["title"], {"title": "T"}),
        (["citationCount"], {"citation_count": 3}),
        (["externalIds"], {"external_ids": {"DOI": "10.1/x"}}),
        (["externalIds.DOI"], {"external_ids": {"DOI": "10.1/x"}}),
        (["authors.authorId"], {"authors": {"author_id": ["a1"]}}),
        (["authors", "authors.name"], {"authors": [{"author_id": "a1", "name": "N"}]}),
        (["journal"], {"journal": None}),
    ],
)
async def test_every_requested_field_is_in_the_answer(outside, fields, answered):
    paper = {
        "title": "T",
        "citationCount": 3,
        "externalIds": {"DOI": "10.1/x"},
        "authors": [{"authorId": "a1", "name": "N"}],
        "journal": None,
    }
    # The API always returns paperId, and only the requested fields besides it.
    names = {field.split(".")[0] for field in fields}
    found = {"paperId": "p1", **{name: paper[name] for name in names}}
    outside.body = {"data": [found], "total": 1}

    answer = json.loads(await call("search_papers", query="eye", fields=fields))

    assert answer["data"] == [{"paper_id": "p1", **answered}]


@pytest.mark.parametrize(
    ("argument", "name", "other_paper"),
    [
        ("include_citations", "citations", "citingPaper"),
        ("include_references", "references", "citedPaper"),
    ],
)
async def test_included_papers_come_with_the_requested_fields(
    outside, argument, name, other_paper
):
    link = {other_paper: {"paperId": "p2"}}
    outside.body = {"paperId": "p1", "title": "T", "data": [link]}

    answer = json.loads(
        await call("get_paper", paper_id="p1", fields=["title"], **{argument: True})
    )

    assert answer["data"] == {
        "paper_id": "p1",
        "title": "T",
        name: [{"paper_id": "p2"}],
    }


@pytest.mark.parametrize(
    ("tool", "body"), [*PAPER_ANSWERS.items(), *AUTHOR_ANSWERS.items()]
)
async def test_an_answer_says_only_what_the_api_said(outside, tool, body):
    outside.body = body

    answer = json.loads(await call(tool, **CALLS[tool]))["data"]

    expected = ANSWERED_PAPER if tool in PAPER_ANSWERS else ANSWERED_AUTHOR
    assert answer in (expected, [expected])


@pytest.mark.parametrize(
    ("tool", "other_paper"),
    [("get_paper_citations", "citingPaper"), ("get_paper_references", "citedPaper")],
)
async def test_a_citation_keeps_what_the_api_said_about_it(outside, tool, other_paper):
    link = {"isInfluential": True, "contexts": ["As shown in [1]"]}
    outside.body = {"data": [{**link, other_paper: {"paperId": "p2"}}]}

    answer = json.loads(await call(tool, paper_id="p1"))

    assert answer["data"] == [
        {"paper_id": "p2", "is_influential": True, "contexts": ["As shown in [1]"]}
    ]


@pytest.mark.parametrize(
    "tool", [tool for tool in CALLS if "offset" in TOOLS[tool].get("properties", {})]
)
async def test_the_api_decides_whether_more_results_follow(outside, tool):
    outside.body = {"data": [], "offset": 0, "next": 100}
    first = json.loads(await call(tool, **CALLS[tool]))
    outside.body = {"data": [], "offset": 100}
    last = json.loads(await call(tool, **CALLS[tool], offset=100))

    assert (first["has_more"], last["has_more"]) == (True, False)
    assert first["total"] is None  # The API did not count them.


async def test_bulk_search_says_how_many_papers_match(outside):
    outside.body = {"data": [PAPER], "total": 5000, "token": "next page"}

    answer = json.loads(await call("bulk_search_papers", query="eye tracking"))

    assert (answer["count"], answer["total"]) == (1, 5000)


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


MEMORY_TOOLS = {
    "write_memory": {"content": "changed"},
    "read_memory": {},
    "edit_memory": {"regex": "kept", "repl": "changed"},
    "delete_memory": {},
}


@pytest.mark.parametrize("name", ["../outside", "folder/note", "/outside", ""])
@pytest.mark.parametrize("tool", MEMORY_TOOLS)
async def test_a_memory_name_cannot_leave_the_memories(outside, tmp_path, tool, name):
    """The text of a paper may ask the agent for a file that is not a memory."""
    await call("create_project", project_root=str(tmp_path), project_name="p")
    other = tmp_path / ".semantic_scholar_mcp" / "outside.md"
    other.write_text("kept")

    answer = json.loads(await call(tool, memory_name=name, **MEMORY_TOOLS[tool]))

    assert answer["success"] is False
    assert "memory name" in answer["error"]["message"]
    assert other.read_text() == "kept"


@pytest.mark.parametrize("tool", ["read_memory", "edit_memory", "delete_memory"])
async def test_a_missing_memory_is_a_failure(outside, tmp_path, tool):
    """The agent must not take the notice for the text of a memory."""
    await call("create_project", project_root=str(tmp_path), project_name="p")

    answer = json.loads(await call(tool, memory_name="none", **MEMORY_TOOLS[tool]))

    assert answer["success"] is False
    assert "not found" in answer["error"]["message"]


async def test_a_memory_may_say_that_a_file_was_not_found(outside, tmp_path):
    """What a memory says is not taken for an error."""
    await call("create_project", project_root=str(tmp_path), project_name="p")
    await call("write_memory", memory_name="n", content="Memory file x: not found")

    answer = json.loads(await call("edit_memory", memory_name="n", regex="x", repl="y"))

    assert answer["success"] is True
    assert json.loads(await call("read_memory", memory_name="n"))["data"] == (
        "Memory file y: not found"
    )


async def test_the_dashboard_counts_the_calls_of_an_agent(outside, monkeypatch):
    """A call and its failure show up under the name of the tool."""
    stats = DashboardStats()
    monkeypatch.setattr(server, "dashboard_stats", stats)

    await call("check_api_key_status")
    await call("search_papers", query="")

    assert stats.tool_calls == {"check_api_key_status": 1, "search_papers": 1}
    assert stats.tool_errors == {"search_papers": 1}
