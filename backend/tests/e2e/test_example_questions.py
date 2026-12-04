"""Every example question the web page offers gets a direct answer from the offline model."""

import json
import re
from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from rag_pr_gate.api.app import create_app

ROOT = Path(__file__).resolve().parents[3]

# What a direct answer to each example question must contain.
EXPECTED = {
    "How do I enable HTTP/2?": "httpx.AsyncClient(http2=True)",
    "What is the default timeout?": "The default timeout for network inactivity is five seconds.",
    "How do I use a proxy?": 'httpx.Client(proxy="http://localhost:8030")',
}


def example_questions() -> list[str]:
    """The presets the web page shows, read from its API client module."""
    source = (ROOT / "web" / "lib" / "api.ts").read_text()
    default = re.search(r'DEFAULT_QUESTION = "([^"]+)"', source)
    presets = re.search(r"PRESETS = \[(.*?)\];", source, re.DOTALL)
    assert default
    assert presets
    listed = re.findall(r'"([^"]+)"|DEFAULT_QUESTION', presets.group(1))
    return [q or default.group(1) for q in listed]


@pytest.fixture(scope="module")
def client() -> Iterator[TestClient]:
    with TestClient(create_app()) as c:
        yield c


def _ask(client: TestClient, question: str) -> str:
    message = {"id": "m1", "role": "user", "parts": [{"type": "text", "text": question}]}
    body = {"trigger": "submit-message", "id": "c1", "messages": [message]}
    with client.stream("POST", "/api/chat", json=body) as response:
        assert response.status_code == 200
        events = [json.loads(e[6:]) for e in response.iter_lines() if e.startswith("data: {")]
    return "".join(e["delta"] for e in events if e["type"] == "text-delta")


def test_every_example_question_has_an_expected_answer() -> None:
    assert sorted(example_questions()) == sorted(EXPECTED)


@pytest.mark.parametrize("question", sorted(EXPECTED))
def test_example_question_gets_a_direct_cited_answer(client: TestClient, question: str) -> None:
    answer = _ask(client, question)
    assert EXPECTED[question] in answer
    assert "future version" not in answer
    assert re.search(r"\[\d+\]$", answer)
