"""A monthly spending cap for real model calls. Pure: the caller passes the time and the spend."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal

PER_MILLION = Decimal(1_000_000)


class BudgetExceededError(Exception):
    """Raised before a model call once this month's spend has reached the cap."""

    def __init__(self, month: str, limit_usd: Decimal, retry_after_s: int) -> None:
        super().__init__(f"the monthly budget of ${limit_usd} for {month} is used up")
        self.month = month
        self.limit_usd = limit_usd
        self.retry_after_s = retry_after_s


@dataclass(frozen=True, slots=True)
class Prices:
    """US dollars per million tokens."""

    input_per_mtok: Decimal
    output_per_mtok: Decimal
    embedding_per_mtok: Decimal

    def chat(self, input_tokens: int, output_tokens: int) -> Decimal:
        return (
            Decimal(input_tokens) * self.input_per_mtok
            + Decimal(output_tokens) * self.output_per_mtok
        ) / PER_MILLION

    def embedding(self, tokens: int) -> Decimal:
        return Decimal(tokens) * self.embedding_per_mtok / PER_MILLION


def month_of(now: datetime) -> str:
    """The calendar month in UTC, as `YYYY-MM`. Spend resets when it changes."""
    return now.astimezone(UTC).strftime("%Y-%m")


def seconds_until_next_month(now: datetime) -> int:
    utc = now.astimezone(UTC)
    year, month = (utc.year + 1, 1) if utc.month == 12 else (utc.year, utc.month + 1)
    start = datetime(year, month, 1, tzinfo=UTC)
    return max(1, int((start - utc).total_seconds() + 0.999))


@dataclass(frozen=True, slots=True)
class MonthlyBudget:
    """At most `limit_usd` per calendar month. A limit of 0 refuses every call."""

    limit_usd: Decimal

    def check(self, spent_usd: Decimal, now: datetime) -> None:
        if spent_usd >= self.limit_usd:
            raise BudgetExceededError(month_of(now), self.limit_usd, seconds_until_next_month(now))
