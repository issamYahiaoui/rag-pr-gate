"""Where the monthly model spend is kept: in memory, or in a JSON file that survives restarts."""

from __future__ import annotations

import json
import os
import threading
from decimal import Decimal
from pathlib import Path

from pydantic import TypeAdapter

_SPEND = TypeAdapter(dict[str, Decimal])


class InMemorySpendLedger:
    """Resets when the process restarts. Use a file ledger where a restart must not reset it."""

    def __init__(self) -> None:
        self._spend: dict[str, Decimal] = {}

    def spent(self, month: str) -> Decimal:
        return self._spend.get(month, Decimal(0))

    def add(self, month: str, usd: Decimal) -> None:
        self._spend[month] = self.spent(month) + usd


class JsonFileSpendLedger:
    """Spend per month in one JSON file, rewritten atomically after each charge.

    Safe for one server process; several processes sharing the file would lose updates.
    """

    def __init__(self, path: Path) -> None:
        self.path = path
        self._lock = threading.Lock()
        self._spend = self._read()

    def _read(self) -> dict[str, Decimal]:
        if not self.path.exists():
            return {}
        return _SPEND.validate_json(self.path.read_bytes())

    def spent(self, month: str) -> Decimal:
        with self._lock:
            return self._spend.get(month, Decimal(0))

    def add(self, month: str, usd: Decimal) -> None:
        with self._lock:
            self._spend[month] = self._spend.get(month, Decimal(0)) + usd
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.path.with_suffix(self.path.suffix + ".tmp")
            tmp.write_text(json.dumps({k: str(v) for k, v in self._spend.items()}, indent=2))
            os.replace(tmp, self.path)
