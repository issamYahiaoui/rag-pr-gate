"""Use case: measure retrieval latency with a warm-up and many measured runs."""

from __future__ import annotations

import time
from dataclasses import dataclass
from statistics import quantiles

from rag_pr_gate.application.ports import Retriever


@dataclass(frozen=True, slots=True)
class LatencyStats:
    runs: int
    p50_ms: float
    p95_ms: float
    mean_ms: float


def percentile_stats(samples_s: list[float]) -> LatencyStats:
    ms = sorted(s * 1000 for s in samples_s)
    cuts = quantiles(ms, n=100, method="inclusive")
    return LatencyStats(
        runs=len(ms),
        p50_ms=round(cuts[49], 3),
        p95_ms=round(cuts[94], 3),
        mean_ms=round(sum(ms) / len(ms), 3),
    )


async def measure_retrieval(
    retriever: Retriever, queries: list[str], k: int, runs: int, warmup: int
) -> list[float]:
    """Latency of each measured run, in seconds, on a monotonic clock."""
    if runs < 30:
        raise ValueError("at least 30 measured runs are required")
    for i in range(warmup):
        await retriever.retrieve(queries[i % len(queries)], k)
    samples: list[float] = []
    for i in range(runs):
        started = time.perf_counter()
        await retriever.retrieve(queries[i % len(queries)], k)
        samples.append(time.perf_counter() - started)
    return samples
