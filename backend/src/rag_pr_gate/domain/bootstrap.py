"""Bootstrap confidence intervals for eval metrics.

With 50 cases one question that flips moves recall by 0.02, so a delta on its own does not say
whether a change helped or hurt. Resampling the cases shows how far the metric moves when only
the choice of questions changes. Base and head are scored on the same cases, so the interval
for a delta resamples case ids and takes the per-case difference (a paired bootstrap), which is
tighter and more honest than comparing two independent intervals.

The resampler is seeded, so the same reports always give the same interval.
"""

from __future__ import annotations

import random
from collections.abc import Sequence
from dataclasses import dataclass
from statistics import fmean

DEFAULT_RESAMPLES = 2000
DEFAULT_CONFIDENCE = 0.95
DEFAULT_SEED = 20261210


@dataclass(frozen=True, slots=True)
class Interval:
    low: float
    high: float

    def contains(self, value: float) -> bool:
        return self.low <= value <= self.high


def _percentile(sorted_values: Sequence[float], share: float) -> float:
    """Linear interpolation between closest ranks, as `numpy.percentile` does by default."""
    position = share * (len(sorted_values) - 1)
    lower = int(position)
    upper = min(lower + 1, len(sorted_values) - 1)
    weight = position - lower
    return sorted_values[lower] * (1 - weight) + sorted_values[upper] * weight


def bootstrap_mean(
    values: Sequence[float],
    resamples: int = DEFAULT_RESAMPLES,
    confidence: float = DEFAULT_CONFIDENCE,
    seed: int = DEFAULT_SEED,
) -> Interval | None:
    """Percentile interval of the mean of `values`; `None` when there is nothing to resample."""
    if not values:
        return None
    if not 0 < confidence < 1:
        raise ValueError("confidence must be between 0 and 1")
    if resamples < 1:
        raise ValueError("resamples must be at least 1")
    rng = random.Random(seed)
    n = len(values)
    means = sorted(fmean(rng.choices(values, k=n)) for _ in range(resamples))
    tail = (1 - confidence) / 2
    return Interval(round(_percentile(means, tail), 4), round(_percentile(means, 1 - tail), 4))


def paired_differences(base: dict[str, float], head: dict[str, float]) -> list[float]:
    """`head - base` for each case scored in both reports, in case-id order."""
    return [head[cid] - base[cid] for cid in sorted(set(base) & set(head))]
