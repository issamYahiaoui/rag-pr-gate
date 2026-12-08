"""HTTP transport. Each route validates input, calls one use case or port, maps the result."""

from __future__ import annotations

import logging
import os
import time
from collections.abc import AsyncGenerator, AsyncIterable
from contextlib import asynccontextmanager

import uvicorn
from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, StreamingResponse
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
from pydantic_ai.ui.vercel_ai import VercelAIAdapter

from rag_pr_gate.adapters import telemetry
from rag_pr_gate.adapters.loaders import PublicUrlFetcher
from rag_pr_gate.api.limits import PublicLimitsMiddleware
from rag_pr_gate.api.schemas import (
    Health,
    IngestResponse,
    IngestUrlRequest,
    PassageOut,
    RetrieveRequest,
    RetrieveResponse,
)
from rag_pr_gate.application.ingest import chunk_documents
from rag_pr_gate.bootstrap import Container, build_container, chunker_for
from rag_pr_gate.config import Settings
from rag_pr_gate.domain.addresses import NonPublicAddressError
from rag_pr_gate.domain.budget import BudgetExceededError
from rag_pr_gate.domain.models import Chunk, Document
from rag_pr_gate.domain.rate_limit import SlidingWindowLimiter

log = logging.getLogger("rag_pr_gate.api")
os.environ.setdefault("PYDANTIC_AI_NO_BANNER", "1")


class State:
    def __init__(self, container: Container) -> None:
        self.container = container
        self.documents: list[Document] = []
        self.chunks: list[Chunk] = []

    async def reindex(self, documents: list[Document]) -> None:
        chunks = chunk_documents(documents, chunker_for(self.container.settings))
        await self.container.retriever.index(chunks)
        self.documents, self.chunks = documents, chunks


def create_app(settings: Settings | None = None, container: Container | None = None) -> FastAPI:
    state = State(container or build_container(settings))

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncGenerator[None]:
        try:
            await state.reindex(state.container.source.load())
        except BudgetExceededError as exc:  # serve refusals instead of failing to start
            log.warning("starting without an index: %s", exc)
        log.info("indexed %d chunks with %s", len(state.chunks), state.container.retriever.name)
        yield

    settings = state.container.settings
    app = FastAPI(
        title="Gatekeeper",
        version="0.0.0",
        lifespan=lifespan,
        max_body_size=settings.max_body_bytes,
    )
    app.add_middleware(
        PublicLimitsMiddleware,
        limiter=SlidingWindowLimiter(limit=settings.rate_limit_per_minute),
        timeout_s=settings.request_timeout_s,
        client_ip_header=settings.client_ip_header,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["GET", "POST"],
        allow_headers=["*"],
    )
    if telemetry.enabled():
        FastAPIInstrumentor.instrument_app(app)

    @app.exception_handler(BudgetExceededError)
    async def budget_used_up(_: Request, exc: BudgetExceededError) -> JSONResponse:  # pyright: ignore[reportUnusedFunction]
        return JSONResponse(
            {"detail": "The monthly budget for model calls is used up. Try again next month."},
            status_code=503,
            headers={"retry-after": str(exc.retry_after_s)},
        )

    @app.get("/health")
    async def health() -> Health:
        s = state.container.settings
        return Health(
            status="ok", retriever=s.retriever, provider=s.provider, chunks=len(state.chunks)
        )

    @app.post("/api/retrieve")
    async def retrieve(body: RetrieveRequest) -> RetrieveResponse:
        results = await state.container.retriever.retrieve(body.query, body.k)
        return RetrieveResponse(
            retriever=state.container.retriever.name,
            passages=[PassageOut.of(r.chunk, r.score) for r in results],
        )

    @app.get("/api/passages/{chunk_id:path}")
    async def passage(chunk_id: str) -> PassageOut:
        chunk = state.container.retriever.get(chunk_id)
        if chunk is None:
            raise HTTPException(status_code=404, detail="passage not found")
        return PassageOut.of(chunk)

    @app.post("/api/ingest")
    async def ingest_url(body: IngestUrlRequest) -> IngestResponse:
        if not settings.ingest_enabled:
            raise HTTPException(status_code=403, detail="ingestion is turned off on this server")
        try:
            document = await PublicUrlFetcher().fetch(str(body.url))
        except NonPublicAddressError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        others = [d for d in state.documents if d.doc_id != document.doc_id]
        await state.reindex([*others, document])
        return IngestResponse(documents=len(state.documents), chunks=len(state.chunks))

    @app.post("/api/chat")
    async def chat(request: Request) -> Response:
        if state.container.budget:  # refuse before the stream starts, not inside it
            state.container.budget.ensure_available()
        started = time.perf_counter()
        response = await VercelAIAdapter[None, str].dispatch_request(
            request, agent=state.container.agent, sdk_version=7
        )
        if not isinstance(response, StreamingResponse):
            return response
        return StreamingResponse(
            _measure_ttft(response.body_iterator, started),
            status_code=response.status_code,
            headers=dict(response.headers),
        )

    return app


Body = str | bytes | memoryview


async def _measure_ttft(body: AsyncIterable[Body], started: float) -> AsyncGenerator[Body]:
    seen = False
    async for chunk in body:
        text = chunk if isinstance(chunk, str) else bytes(chunk).decode(errors="ignore")
        if not seen and '"text-delta"' in text:
            telemetry.time_to_first_token.record(time.perf_counter() - started)
            seen = True
        yield chunk


def main() -> None:

    telemetry.setup()
    uvicorn.run(create_app(), host="0.0.0.0", port=int(os.environ.get("PORT", "8000")))
