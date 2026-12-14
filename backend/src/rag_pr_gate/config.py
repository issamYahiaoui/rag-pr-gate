"""Configuration from the environment, validated by pydantic-settings."""

from __future__ import annotations

from decimal import Decimal
from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from rag_pr_gate.domain.fusion import DEFAULT_CANDIDATES

REPO_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="GATE_", env_file=".env", extra="ignore")

    provider: Literal["fake", "openai"] = "fake"
    llm_base_url: str = "https://api.openai.com/v1"
    llm_api_key: SecretStr = SecretStr("")
    chat_model: str = "gpt-4.1-mini"
    judge_model: str = "gpt-4.1-mini"
    embedding_model: str = "text-embedding-3-small"
    embedding_dimensions: int = Field(default=1536, gt=0)

    qdrant_url: str = ":memory:"
    collection: str = "gatekeeper"
    retriever: Literal["handrolled", "llamaindex"] = "handrolled"
    chunker: Literal["fixed", "markdown"] = "markdown"
    chunk_size: int = Field(default=1000, gt=100)
    top_k: int = Field(default=5, gt=0, le=50)
    candidates: int = Field(default=DEFAULT_CANDIDATES, gt=0)
    rerank: bool = False
    # "overlap" reorders by query-term coverage; "model" asks a chat model to grade each passage.
    reranker: Literal["overlap", "model"] = "overlap"
    rerank_model: str = "gpt-4.1-mini"

    corpus_dir: Path = REPO_ROOT / "corpus"
    eval_file: Path = REPO_ROOT / "evals" / "cases.jsonl"
    gate_threshold: float = Field(default=0.02, ge=0.0, le=1.0)

    cors_origins: list[str] = ["http://localhost:3000"]

    # Limits for a public deployment. The playground runs with these on.
    rate_limit_per_minute: int = Field(default=60, ge=0)  # per client on /api/; 0 turns it off
    max_body_bytes: int = Field(default=64_000, gt=0)
    request_timeout_s: float = Field(default=30.0, gt=0)
    client_ip_header: str | None = None  # e.g. cf-connecting-ip behind Cloudflare
    ingest_enabled: bool = True  # POST /api/ingest fetches a URL and changes the shared index

    # Spending cap for real providers (fakes cost nothing). Calls are refused for the rest of
    # the calendar month (UTC) once the cap is reached. Prices are US dollars per million
    # tokens; set them to your provider's prices for the configured models.
    monthly_budget_usd: Decimal = Field(default=Decimal("5"), ge=0)
    budget_file: Path | None = None  # JSON spend ledger; unset keeps it in memory
    price_input_per_mtok: Decimal = Field(default=Decimal("0.40"), ge=0)
    price_output_per_mtok: Decimal = Field(default=Decimal("1.60"), ge=0)
    price_embedding_per_mtok: Decimal = Field(default=Decimal("0.02"), ge=0)

    @field_validator("budget_file", mode="before")
    @classmethod
    def _blank_means_unset(cls, value: object) -> object:
        return None if isinstance(value, str) and not value.strip() else value

    @model_validator(mode="after")
    def _real_providers_are_rate_limited(self) -> Settings:
        if self.provider != "fake" and self.rate_limit_per_minute == 0:
            raise ValueError("a real provider needs GATE_RATE_LIMIT_PER_MINUTE above 0")
        return self
