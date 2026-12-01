"""End-to-end happy path over HTTP with fakes: index the corpus, retrieve, chat, open a citation."""

import json
from collections.abc import Iterator
from urllib.parse import quote

import pytest
from fastapi.testclient import TestClient

from rag_pr_gate.api.app import create_app


@pytest.fixture(scope="module")
def client() -> Iterator[TestClient]:
    with TestClient(create_app()) as c:
        yield c


def test_health_reports_an_indexed_corpus(client: TestClient) -> None:
    body = client.get("/health").json()
    assert body["status"] == "ok"
    assert body["chunks"] > 100


def test_retrieve_validates_input(client: TestClient) -> None:
    assert client.post("/api/retrieve", json={"query": ""}).status_code == 422
    assert client.post("/api/retrieve", json={"query": "x", "k": 0}).status_code == 422


def test_chat_streams_an_answer_whose_citation_opens_the_source_passage(client: TestClient) -> None:
    body = {
        "trigger": "submit-message",
        "id": "chat-1",
        "messages": [
            {
                "id": "m1",
                "role": "user",
                "parts": [{"type": "text", "text": "How do I enable HTTP/2 support?"}],
            }
        ],
    }
    with client.stream("POST", "/api/chat", json=body) as response:
        assert response.status_code == 200
        events = [
            json.loads(line[6:]) for line in response.iter_lines() if line.startswith("data: {")
        ]
    output = next(e for e in events if e["type"] == "tool-output-available")["output"]
    text = "".join(e["delta"] for e in events if e["type"] == "text-delta")
    assert "[1]" in text
    cited = output[0]
    passage = client.get(f"/api/passages/{quote(cited['chunk_id'], safe='/')}").json()
    assert passage["text"] == cited["text"]
    assert passage["doc_id"].startswith("httpx/")


def test_unknown_passage_is_404(client: TestClient) -> None:
    assert client.get("/api/passages/nope%231").status_code == 404


def test_ingest_refuses_private_addresses(client: TestClient) -> None:
    response = client.post("/api/ingest", json={"url": "http://127.0.0.1/admin"})
    assert response.status_code == 400
