"""One indexed corpus per retriever, shared by every case, and one event loop to run them on."""

from __future__ import annotations

import asyncio
import os
from collections.abc import Iterator
from dataclasses import dataclass

import pytest

from rag_pr_gate.application.ingest import IngestCorpus
from rag_pr_gate.bootstrap import Container, build_container, chunker_for
from rag_pr_gate.config import Settings
from rag_pr_gate.domain.models import Document

os.environ.setdefault("PYDANTIC_AI_NO_BANNER", "1")

RETRIEVERS = ("handrolled", "llamaindex")


@dataclass
class Indexed:
    container: Container
    documents: dict[str, Document]


@dataclass
class Gate:
    runner: asyncio.Runner
    indexed: dict[str, Indexed]


@pytest.fixture(scope="session")
def gate() -> Iterator[Gate]:
    with asyncio.Runner() as runner:
        indexed: dict[str, Indexed] = {}
        for name in RETRIEVERS:
            settings = Settings.model_validate({"retriever": name})
            container = build_container(settings)
            ingest = IngestCorpus(container.source, chunker_for(settings), container.retriever)
            runner.run(ingest())
            documents = {d.doc_id: d for d in container.source.load()}
            indexed[name] = Indexed(container, documents)
        yield Gate(runner, indexed)
