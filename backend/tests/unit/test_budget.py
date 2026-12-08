from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path

import pytest
from pydantic import ValidationError

from rag_pr_gate.adapters.spend_ledger import InMemorySpendLedger, JsonFileSpendLedger
from rag_pr_gate.application.budget import BudgetGuard
from rag_pr_gate.config import Settings
from rag_pr_gate.domain.budget import (
    BudgetExceededError,
    MonthlyBudget,
    Prices,
    month_of,
    seconds_until_next_month,
)

PRICES = Prices(Decimal("0.40"), Decimal("1.60"), Decimal("0.02"))


def test_prices_are_per_million_tokens() -> None:
    assert PRICES.chat(1_000_000, 0) == Decimal("0.40")
    assert PRICES.chat(500_000, 250_000) == Decimal("0.60")
    assert PRICES.embedding(2_000_000) == Decimal("0.04")


def test_the_month_is_the_utc_calendar_month() -> None:
    assert month_of(datetime(2026, 12, 31, 23, 59, tzinfo=UTC)) == "2026-12"
    assert seconds_until_next_month(datetime(2026, 12, 31, 23, 59, tzinfo=UTC)) == 60
    assert seconds_until_next_month(datetime(2026, 2, 28, tzinfo=UTC)) == 86_400


def test_the_budget_refuses_once_spend_reaches_the_limit() -> None:
    budget = MonthlyBudget(Decimal("1"))
    now = datetime(2026, 12, 7, tzinfo=UTC)
    budget.check(Decimal("0.99"), now)
    with pytest.raises(BudgetExceededError) as refused:
        budget.check(Decimal("1"), now)
    assert refused.value.month == "2026-12"
    assert refused.value.retry_after_s == seconds_until_next_month(now)


def test_a_zero_budget_refuses_every_call() -> None:
    with pytest.raises(BudgetExceededError):
        MonthlyBudget(Decimal("0")).check(Decimal("0"), datetime(2026, 1, 1, tzinfo=UTC))


def test_the_guard_charges_calls_and_resets_next_month() -> None:
    now = [datetime(2026, 12, 7, tzinfo=UTC)]
    guard = BudgetGuard(MonthlyBudget(Decimal("1")), PRICES, InMemorySpendLedger(), lambda: now[0])
    guard.charge_chat(1_000_000, 300_000)  # 0.40 + 0.48
    guard.ensure_available()
    guard.charge_embedding(6_000_000)  # 0.12, total 1.00
    assert guard.spent_this_month() == Decimal("1.00")
    with pytest.raises(BudgetExceededError):
        guard.ensure_available()
    now[0] = datetime(2027, 1, 1, tzinfo=UTC)
    guard.ensure_available()
    assert guard.spent_this_month() == 0


def test_the_file_ledger_survives_a_restart(tmp_path: Path) -> None:
    path = tmp_path / "spend" / "ledger.json"
    JsonFileSpendLedger(path).add("2026-12", Decimal("0.25"))
    ledger = JsonFileSpendLedger(path)
    ledger.add("2026-12", Decimal("0.5"))
    assert JsonFileSpendLedger(path).spent("2026-12") == Decimal("0.75")
    assert JsonFileSpendLedger(path).spent("2027-01") == 0


def test_a_real_provider_must_be_rate_limited() -> None:
    with pytest.raises(ValidationError, match="RATE_LIMIT"):
        Settings(provider="openai", rate_limit_per_minute=0)
    assert Settings(provider="fake", rate_limit_per_minute=0).rate_limit_per_minute == 0


def test_a_blank_budget_file_keeps_the_spend_in_memory() -> None:
    assert Settings(budget_file="").budget_file is None  # pyright: ignore[reportArgumentType]
    assert Settings(budget_file="spend.json").budget_file == Path("spend.json")  # pyright: ignore[reportArgumentType]
