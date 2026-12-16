"""Composition root: builds adapters from settings and wires them into use cases."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from pydantic_ai import Agent
from pydantic_ai.models import Model
from pydantic_ai.models.openai import OpenAIChatModel
from pydantic_ai.providers.openai import OpenAIProvider

from rag_pr_gate.adapters.budgeted_model import BudgetedModel
from rag_pr_gate.adapters.fake_embedder import HashingEmbedder
from rag_pr_gate.adapters.fake_model import fake_chat_model
from rag_pr_gate.adapters.hybrid_retriever import HandRolledHybridRetriever
from rag_pr_gate.adapters.instrumented_retriever import InstrumentedRetriever
from rag_pr_gate.adapters.judges import LLMJudge, OverlapJudge
from rag_pr_gate.adapters.llamaindex_retriever import LlamaIndexRetriever
from rag_pr_gate.adapters.loaders import DirectorySource
from rag_pr_gate.adapters.model_reranker import ModelReranker, fake_rerank_model
from rag_pr_gate.adapters.overlap_reranker import OverlapReranker
from rag_pr_gate.adapters.pydantic_ai_embedder import OpenAICompatibleEmbedder
from rag_pr_gate.adapters.qdrant_store import QdrantVectorStore, open_client
from rag_pr_gate.adapters.rag_agent import PydanticAIAnswerer, build_rag_agent
from rag_pr_gate.adapters.spend_ledger import InMemorySpendLedger, JsonFileSpendLedger
from rag_pr_gate.application.budget import BudgetGuard
from rag_pr_gate.application.ports import Embedder, Judge, Reranker, Retriever, SpendLedger
from rag_pr_gate.config import Settings
from rag_pr_gate.domain.budget import MonthlyBudget, Prices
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
    budget: BudgetGuard | None


def budget_guard(settings: Settings) -> BudgetGuard | None:
    """The monthly cap for real providers. Fakes spend nothing, so they get none."""
    if settings.provider == "fake":
        return None
    ledger: SpendLedger = (
        JsonFileSpendLedger(settings.budget_file) if settings.budget_file else InMemorySpendLedger()
    )
    prices = Prices(
        settings.price_input_per_mtok,
        settings.price_output_per_mtok,
        settings.price_embedding_per_mtok,
    )
    return BudgetGuard(MonthlyBudget(settings.monthly_budget_usd), prices, ledger)


def _chat_model(
    settings: Settings,
    name: str,
    guard: BudgetGuard | None,
    fake: Callable[[], Model] = fake_chat_model,
) -> Model:
    if settings.provider == "fake":
        model: Model = fake()
    else:
        provider = OpenAIProvider(
            base_url=settings.llm_base_url, api_key=settings.llm_api_key.get_secret_value()
        )
        model = OpenAIChatModel(name, provider=provider)
    return BudgetedModel(model, guard) if guard else model


def _embedder(settings: Settings, guard: BudgetGuard | None) -> Embedder:
    if settings.provider == "fake":
        return HashingEmbedder()
    return OpenAICompatibleEmbedder(
        settings.embedding_model,
        settings.llm_base_url,
        settings.llm_api_key.get_secret_value(),
        settings.embedding_dimensions,
        guard=guard,
    )


def _reranker(settings: Settings, guard: BudgetGuard | None) -> Reranker | None:
    if not settings.rerank:
        return None
    if settings.reranker == "model":
        model = _chat_model(settings, settings.rerank_model, guard, fake=fake_rerank_model)
        return ModelReranker(model, window=settings.candidates)
    return OverlapReranker()


def _retriever(settings: Settings, embedder: Embedder, guard: BudgetGuard | None) -> Retriever:
    if settings.retriever == "llamaindex":
        # Same Qdrant as the hand-rolled retriever, in a collection of its own.
        client = open_client(settings.qdrant_url)
        collection = f"{settings.collection}-llamaindex"
        return LlamaIndexRetriever(embedder, client, collection, candidates=settings.candidates)
    store = QdrantVectorStore.connect(settings.qdrant_url, settings.collection, embedder.dimensions)
    reranker = _reranker(settings, guard)
    return HandRolledHybridRetriever(embedder, store, reranker, candidates=settings.candidates)


def build_container(
    settings: Settings | None = None, guard: BudgetGuard | None = None
) -> Container:
    """Wire the adapters. `guard` defaults to `budget_guard(settings)`; pass one to meter fakes."""
    settings = settings or Settings()
    guard = guard or budget_guard(settings)
    embedder = _embedder(settings, guard)
    retriever = InstrumentedRetriever(_retriever(settings, embedder, guard))
    chat_model = _chat_model(settings, settings.chat_model, guard)
    agent = build_rag_agent(chat_model, retriever, settings.top_k)
    judge: Judge = (
        OverlapJudge()
        if settings.provider == "fake"
        else LLMJudge(_chat_model(settings, settings.judge_model, guard))
    )
    return Container(
        settings=settings,
        embedder=embedder,
        retriever=retriever,
        agent=agent,
        answerer=PydanticAIAnswerer(agent, retriever),
        judge=judge,
        source=DirectorySource(settings.corpus_dir),
        budget=guard,
    )


def chunker_for(settings: Settings) -> ChunkingStrategy:
    return make_chunker(settings.chunker, settings.chunk_size)
