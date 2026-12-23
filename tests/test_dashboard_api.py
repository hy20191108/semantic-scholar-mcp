"""Every page of the dashboard answers, and shows what the server did."""

import re

import pytest

from semantic_scholar_mcp.dashboard import DashboardAPI, DashboardStats

pytestmark = pytest.mark.timeout(3)


@pytest.fixture
def stats():
    return DashboardStats()


@pytest.fixture
def messages():
    """The log is empty when the server hands it to the dashboard."""
    return []


@pytest.fixture
def client(stats, messages):
    return DashboardAPI(stats=stats, log_messages=messages)._app.test_client()


@pytest.mark.parametrize(
    "path",
    [
        "/dashboard/",
        "/api/health",
        "/api/stats",
        "/api/analytics",
        "/api/performance",
    ],
)
def test_page_answers(client, path):
    assert client.get(path).status_code == 200


def test_page_finds_its_own_files(client):
    page = client.get("/dashboard/").get_data(as_text=True)
    files = re.findall(r'(?:src|href)="(?!https?:|#|data:)([^"]+)"', page)

    assert files
    for file in files:
        path = file if file.startswith("/") else f"/dashboard/{file}"
        assert client.get(path).status_code == 200, file


def test_stats_count_the_calls_and_the_failures(client, stats):
    stats.record_tool_call("search_papers", 0.5, success=True)
    stats.record_tool_call("search_papers", 1.5, success=False)

    answer = client.get("/api/stats").get_json()

    assert answer["summary"]["total_tool_calls"] == 2
    assert answer["summary"]["total_errors"] == 1
    assert answer["tool_stats"]["search_papers"]["avg_time"] == 1.0


def test_tool_can_be_counted_after_the_page_was_opened(client, stats):
    client.get("/api/stats")
    stats.record_tool_call("search_papers", 0.5)

    assert client.get("/api/health").get_json()["total_calls"] == 1


def test_log_shows_the_messages_that_arrive_later(client, messages):
    messages.append("INFO - The server started")

    answer = client.post("/api/logs", json={"start_idx": 0}).get_json()

    assert answer["messages"] == ["INFO - The server started"]
