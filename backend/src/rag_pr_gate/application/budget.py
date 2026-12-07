"""Charges real model calls to a monthly budget and refuses calls once it is used up."""

from __future__ import annotations

import logging
from collections.abc import Callable
from datetime import UTC, datetime
from decimal import Decimal

from rag_pr_gate.application.ports import SpendLedger
from rag_pr_gate.domain.budget import MonthlyBudget, Prices, month_of

log = logging.getLogger("rag_pr_gate.budget")


def utc_now() -> datetime:
    return datetime.now(UTC)


class BudgetGuard:
    """Checked before every provider call and charged after it.

    The check happens before a call starts, so the call that crosses the cap still completes;
    the overshoot is at most the cost of the calls already in flight.
    """

    def __init__(
        self,
        budget: MonthlyBudget,
        prices: Prices,
        ledger: SpendLedger,
        clock: Callable[[], datetime] = utc_now,
    ) -> None:
        self.budget = budget
        self.prices = prices
        self.ledger = ledger
        self.clock = clock

    def ensure_available(self) -> None:
        """Raise `BudgetExceededError` when this month's spend has reached the cap."""
        now = self.clock()
        self.budget.check(self.ledger.spent(month_of(now)), now)

    def spent_this_month(self) -> Decimal:
        return self.ledger.spent(month_of(self.clock()))

    def charge_chat(self, input_tokens: int, output_tokens: int) -> None:
        self._charge(self.prices.chat(input_tokens, output_tokens))

    def charge_embedding(self, tokens: int) -> None:
        self._charge(self.prices.embedding(tokens))

    def _charge(self, usd: Decimal) -> None:
        if usd <= 0:
            return
        month = month_of(self.clock())
        self.ledger.add(month, usd)
        spent = self.ledger.spent(month)
        if spent >= self.budget.limit_usd:
            log.warning("monthly model budget of $%s used up for %s", self.budget.limit_usd, month)
