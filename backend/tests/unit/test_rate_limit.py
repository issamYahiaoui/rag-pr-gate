from rag_pr_gate.domain.rate_limit import SlidingWindowLimiter


def test_allows_up_to_the_limit_then_refuses_with_a_retry_time() -> None:
    limiter = SlidingWindowLimiter(limit=3, window_s=60)
    assert [limiter.check("a", t).allowed for t in (0, 1, 2)] == [True, True, True]
    refused = limiter.check("a", 10)
    assert not refused.allowed
    assert refused.retry_after_s == 50


def test_the_window_slides() -> None:
    limiter = SlidingWindowLimiter(limit=2, window_s=60)
    limiter.check("a", 0)
    limiter.check("a", 30)
    assert not limiter.check("a", 59).allowed
    assert limiter.check("a", 60.5).allowed


def test_clients_are_counted_separately() -> None:
    limiter = SlidingWindowLimiter(limit=1)
    assert limiter.check("a", 0).allowed
    assert not limiter.check("a", 0).allowed
    assert limiter.check("b", 0).allowed


def test_zero_turns_the_limit_off() -> None:
    limiter = SlidingWindowLimiter(limit=0)
    assert all(limiter.check("a", 0).allowed for _ in range(1000))


def test_memory_stays_bounded() -> None:
    limiter = SlidingWindowLimiter(limit=5, max_clients=100)
    for i in range(1000):
        limiter.check(f"client-{i}", float(i))
    assert len(limiter._hits) <= 100  # pyright: ignore[reportPrivateUsage]
