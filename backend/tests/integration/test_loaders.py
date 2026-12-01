import socket
from pathlib import Path

import httpx
import pytest

from rag_pr_gate.adapters.loaders import DirectorySource, PublicUrlFetcher, to_document
from rag_pr_gate.domain.addresses import NonPublicAddressError

FIXTURES = Path(__file__).parent.parent / "fixtures"


def test_directory_source_reads_markdown_and_pdf() -> None:
    docs = DirectorySource(FIXTURES).load()
    by_id = {d.doc_id: d for d in docs}
    assert by_id["guide.md"].title == "Fixture guide"
    assert "Hello PDF" in by_id["hello.pdf"].text


def test_to_document_uses_first_heading_as_title() -> None:
    assert to_document("x.md", b"text\n# Title\n", ".md").title == "Title"


async def test_fetcher_refuses_private_hosts(monkeypatch: pytest.MonkeyPatch) -> None:
    async def fake_getaddrinfo(*_: object, **__: object) -> list[tuple[object, ...]]:
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("10.0.0.5", 443))]

    monkeypatch.setattr("asyncio.base_events.BaseEventLoop.getaddrinfo", fake_getaddrinfo)
    with pytest.raises(NonPublicAddressError):
        await PublicUrlFetcher().fetch("https://internal.example/doc.md")
    with pytest.raises(NonPublicAddressError):
        await PublicUrlFetcher().fetch("file:///etc/passwd")


async def test_fetcher_downloads_from_public_hosts(monkeypatch: pytest.MonkeyPatch) -> None:
    async def fake_getaddrinfo(*_: object, **__: object) -> list[tuple[object, ...]]:
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.215.14", 443))]

    monkeypatch.setattr("asyncio.base_events.BaseEventLoop.getaddrinfo", fake_getaddrinfo)
    transport = httpx.MockTransport(lambda _: httpx.Response(200, text="# Remote\n\nBody."))
    doc = await PublicUrlFetcher(transport=transport).fetch("https://docs.example/remote.md")
    assert doc.title == "Remote"
