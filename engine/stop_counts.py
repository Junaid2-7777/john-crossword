"""Check aggregate practice scores against each reader's consecutive miss limit."""

from __future__ import annotations

from functools import lru_cache

from creator.validation import LIMITS, WORD_COUNT
from solver.referee import PERSONAS


@lru_cache(maxsize=(WORD_COUNT + 1) ** len(PERSONAS))
def feasible(scores: tuple[int, ...]) -> frozenset[tuple[int, int, int]]:
    """Possible (attempts, gave up, stopped early) totals for a valid score triple."""
    totals = {(0, 0, 0)}
    for who, hits in zip(PERSONAS, scores, strict=True):
        limit = LIMITS[who]
        options = []
        # Without a stop, every gap around the hits can hold at most limit - 1 misses.
        if WORD_COUNT - hits <= (hits + 1) * (limit - 1):
            options.append((WORD_COUNT, 0, 0))
        # With a stop, the last gap contains exactly limit misses. The other
        # gaps can contribute zero through hits * (limit - 1) further attempts.
        first = hits + limit
        last = min(WORD_COUNT, first + hits * (limit - 1))
        options.extend((n, 1, int(n < WORD_COUNT)) for n in range(first, last + 1))
        totals = {(a + n, g + stopped, e + early) for a, g, e in totals for n, stopped, early in options}
    return frozenset(totals)


def validate(scores: list[int], attempts: int, gave_up: int, early: int) -> None:
    """Require at least one legal way for the readers to produce these totals."""
    counts = (attempts, gave_up, early)
    if (
        not isinstance(scores, list)
        or len(scores) != len(PERSONAS)
        or any(type(n) is not int or not 0 <= n <= WORD_COUNT for n in scores)
        or any(type(n) is not int for n in counts)
        or counts not in feasible(tuple(scores))
    ):
        raise ValueError("Inconsistent board scores, attempts or stops")
