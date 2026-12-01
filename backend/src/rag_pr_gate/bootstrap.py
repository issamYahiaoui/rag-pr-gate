"""Composition root: builds adapters from settings and wires them into use cases."""

from __future__ import annotations

from dataclasses import dataclass

from pydantic_ai import Agent
from pydantic_ai.models import Model
from pydantic_ai.models.openai import OpenAIChatModel
from pydantic_ai.providers.openai import OpenAIProvider

from rag_pr_gate.adapters.fake_embedder import HashingEmbedder
from rag_pr_gate.adapters.fake_model import fake_chat_model
from rag_pr_gate.adapters.hybrid_retriever import HandRolledHybridRetriever
from rag_pr_gate.adapters.instrumented_retriever import InstrumentedRetriever
from rag_pr_gate.adapters.judges import LLMJudge, OverlapJudge
from rag_pr_gate.adapters.llamaindex_retriever import LlamaIndexRetriever
from rag_pr_gate.adapters.loaders import DirectorySource
from rag_pr_gate.adapters.overlap_reranker import OverlapReranker
from rag_pr_gate.adapters.pydantic_ai_embedder import OpenAICompatibleEmbedder
from rag_pr_gate.adapters.qdrant_store import QdrantVectorStore
from rag_pr_gate.adapters.rag_agent import PydanticAIAnswerer, build_rag_agent
from rag_pr_gate.application.ports import Embedder, Judge, Retriever
from rag_pr_gate.config import Settings
from rag_pr_gate.domain.chunking import ChunkingStrategy, make_chunker


@dataclass
class Container:
    settings: Settings
    embedder: Embedder
    retriever: InstrumentedRetriever
    agent: Agent[None, str]
    answerer: PydanticAIAnswerer
    judge: Judge
    source: DirectorySource


def _chat_model(settings: Settings, name: str) -> Model:
    if settings.provider == "fake":
        return fake_chat_model()
    provider = OpenAIProvider(
        base_url=settings.llm_base_url, api_key=settings.llm_api_key.get_secret_value()
    )
    return OpenAIChatModel(name, provider=provider)


def _embedder(settings: Settings) -> Embedder:
    if settings.provider == "fake":
        return HashingEmbedder()
    return OpenAICompatibleEmbedder(
        settings.embedding_model,
        settings.llm_base_url,
        settings.llm_api_key.get_secret_value(),
        settings.embedding_dimensions,
    )


def _retriever(settings: Settings, embedder: Embedder) -> Retriever:
    if settings.retriever == "llamaindex":
        return LlamaIndexRetriever(embedder, candidates=settings.candidates)
    store = QdrantVectorStore.connect(settings.qdrant_url, settings.collection, embedder.dimensions)
    reranker = OverlapReranker() if settings.rerank else None
    return HandRolledHybridRetriever(embedder, store, reranker, candidates=settings.candidates)


def build_container(settings: Settings | None = None) -> Container:
    settings = settings or Settings()
    embedder = _embedder(settings)
    retriever = InstrumentedRetriever(_retriever(settings, embedder))
    agent = build_rag_agent(_chat_model(settings, settings.chat_model), retriever, settings.top_k)
    judge: Judge = (
        OverlapJudge()
        if settings.provider == "fake"
        else LLMJudge(_chat_model(settings, settings.judge_model))
    )
    return Container(
        settings=settings,
        embedder=embedder,
        retriever=retriever,
        agent=agent,
        answerer=PydanticAIAnswerer(agent, retriever),
        judge=judge,
        source=DirectorySource(settings.corpus_dir),
    )


def chunker_for(settings: Settings) -> ChunkingStrategy:
    return make_chunker(settings.chunker, settings.chunk_size)
