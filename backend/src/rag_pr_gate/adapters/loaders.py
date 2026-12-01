"""Document sources: a directory of Markdown and PDF files, and public URLs."""

from __future__ import annotations

import asyncio
import io
import socket
from pathlib import Path
from urllib.parse import urlparse

import httpx
from pypdf import PdfReader

from rag_pr_gate.domain.addresses import NonPublicAddressError, ensure_public
from rag_pr_gate.domain.models import Document

SUFFIXES = (".md", ".pdf")


def _title(text: str, fallback: str) -> str:
    for line in text.splitlines():
        if line.startswith("# "):
            return line[2:].strip()
    return fallback


def pdf_text(data: bytes) -> str:
    reader = PdfReader(io.BytesIO(data))
    return "\n\n".join((page.extract_text() or "").strip() for page in reader.pages)


def to_document(doc_id: str, data: bytes, suffix: str) -> Document:
    text = pdf_text(data) if suffix == ".pdf" else data.decode("utf-8")
    return Document(doc_id=doc_id, title=_title(text, doc_id), text=text)


class DirectorySource:
    """Every `.md` and `.pdf` file under `root`, in path order."""

    def __init__(self, root: Path) -> None:
        self.root = root

    def load(self) -> list[Document]:
        files = sorted(
            p for p in self.root.rglob("*") if p.suffix in SUFFIXES and p.name != "README.md"
        )
        return [
            to_document(p.relative_to(self.root).as_posix(), p.read_bytes(), p.suffix)
            for p in files
        ]


class PublicUrlFetcher:
    """Fetches a document over HTTP(S) after checking every resolved address is public."""

    def __init__(
        self,
        max_bytes: int = 5_000_000,
        timeout_s: float = 10.0,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self.max_bytes = max_bytes
        self.timeout_s = timeout_s
        self._transport = transport

    async def _check_host(self, host: str, port: int) -> None:
        infos = await asyncio.get_running_loop().getaddrinfo(host, port, type=socket.SOCK_STREAM)
        if not infos:
            raise NonPublicAddressError(f"{host} does not resolve")
        for info in infos:
            ensure_public(str(info[4][0]))

    async def fetch(self, url: str) -> Document:
        parsed = urlparse(url)
        if parsed.scheme not in ("http", "https") or not parsed.hostname:
            raise NonPublicAddressError("only http and https URLs are allowed")
        await self._check_host(parsed.hostname, parsed.port or 443)
        async with httpx.AsyncClient(
            timeout=self.timeout_s, follow_redirects=False, transport=self._transport
        ) as client:
            response = await client.get(url)
            response.raise_for_status()
        data = response.content[: self.max_bytes]
        suffix = ".pdf" if parsed.path.endswith(".pdf") else ".md"
        return to_document(url, data, suffix)
