"""Compare four frozen uses of the same training attempts on two extra editions."""

from __future__ import annotations

import re
from copy import deepcopy
from datetime import date

from creator import policy
from creator.validation import LIMITS, WORD_COUNT
from solver.referee import PERSONAS

ARMS = ("fixed", "overall", "access", "groups")
DAYS = ("2026-12-30", "2026-12-31")
TRIALS = 256
_SLOTS = WORD_COUNT * len(PERSONAS)


def states(frozen: dict) -> dict:
    """Construct selection inputs. Scaled integer ratios must never enter an observation log."""
    policy.rates(frozen)
    if frozen["round"] != 5:
        raise ValueError("Transfer requires the checkpoint after the fifth training update")
    initial = policy.initial_state()
    hits, size = {}, {}
    for key, (a, b) in initial["counts"].items():
        h, m = frozen["counts"][key]
        if h < a or m < b:
            raise ValueError("Training counts cannot be lower than their priors")
        hits[key], size[key] = h - a, h + m - a - b
    if sum(size.values()) > frozen["round"] * _SLOTS:
        raise ValueError("More attempts than training slots")

    def pooled(pools):
        result = policy.initial_state()
        result["round"] = frozen["round"]
        for keys in pools:
            successes = sum(hits[k] for k in keys)
            total = sum(size[k] for k in keys)
            for key in keys:
                n = size[key]
                if n:
                    # Multiply both sides of the hit/miss ratio by the pool size.
                    # This preserves this cell's prior and observed sample weight.
                    a, b = initial["counts"][key]
                    result["counts"][key] = [
                        a * total + n * successes,
                        b * total + n * (total - successes),
                    ]
        return result

    access = [tuple(k for k in policy.CELLS if k.startswith(p)) for p in ("full_", "headline_")]
    return {
        "fixed": initial,
        "overall": pooled([policy.CELLS]),
        "access": pooled(access),
        "groups": deepcopy(frozen),
    }


def _feasible(scores):
    """Possible (attempts, gave up, stopped early) totals given three final scores."""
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
    return totals


def _fingerprint(value):
    return isinstance(value, str) and re.fullmatch("[0-9a-f]{64}", value) is not None


def _day(value):
    return isinstance(value, str) and date.fromisoformat(value).isoformat() == value


def validate_row(row: dict, day: str, offset: int) -> None:
    """Check a saved comparison against its exact place in the search schedule."""
    if (
        not _day(day)
        or type(offset) is not int
        or offset < 0
        or not isinstance(row, dict)
        or set(row) != {"date", "offset", "picks", "boards"}
        or row["date"] != day
        or type(row["offset"]) is not int
        or row["offset"] != offset
    ):
        raise ValueError("Unexpected transfer decision or schedule position")
    picks, boards = row["picks"], row["boards"]
    if (
        not isinstance(picks, dict)
        or set(picks) != set(ARMS)
        or not all(_fingerprint(key) for key in picks.values())
        or not isinstance(boards, dict)
        or set(boards) != set(picks.values())
    ):
        raise ValueError("Expected exactly the four settings and their selected boards")
    for board in boards.values():
        if (
            not isinstance(board, dict)
            or set(board) != {"scores", "attempts", "gave_up", "early", "trace"}
            or not _fingerprint(board["trace"])
        ):
            raise ValueError("Expected scores and a trace fingerprint for every board")
        scores = board["scores"]
        counts = (board["attempts"], board["gave_up"], board["early"])
        if (
            not isinstance(scores, list)
            or len(scores) != len(PERSONAS)
            or any(type(n) is not int or not 0 <= n <= WORD_COUNT for n in scores)
            or any(type(n) is not int for n in counts)
            or counts not in _feasible(scores)
        ):
            raise ValueError("Inconsistent transfer scores, attempts or stops")


def _scope(rows):
    plays = len(rows) * len(PERSONAS)
    arms, distances = {}, {}
    for arm in ARMS:
        chosen = [row["boards"][row["picks"][arm]] for row in rows]
        scores = [s for board in chosen for s in board["scores"]]
        distances[arm] = [sum(map(policy.distance, board["scores"])) for board in chosen]
        arms[arm] = {
            "plays": plays,
            "unique_puzzles": len({(r["date"], r["picks"][arm]) for r in rows}),
            "mean_distance": sum(distances[arm]) / plays,
            "joint": distances[arm].count(0),
            "in_band": sum(s in (5, 6) for s in scores),
            "above": sum(s > 6 for s in scores),
            "below": sum(s < 5 for s in scores),
            "skipped": sum(_SLOTS - b["attempts"] for b in chosen),
            "early": sum(b["early"] for b in chosen),
            "gave_up": sum(b["gave_up"] for b in chosen),
        }
    contrasts = {}
    for arm in ARMS[:-1]:
        changes = [g - c for g, c in zip(distances["groups"], distances[arm], strict=True)]
        contrasts[arm] = {
            "changed": sum(r["picks"]["groups"] != r["picks"][arm] for r in rows),
            "closer": sum(delta < 0 for delta in changes),
            "tied": changes.count(0),
            "worse": sum(delta > 0 for delta in changes),
            "mean_distance_delta": sum(changes) / plays,
        }
    return {
        "pairs": len(rows),
        "actual_plays": sum(len(row["boards"]) for row in rows) * len(PERSONAS),
        "actual_attempts": sum(b["attempts"] for r in rows for b in r["boards"].values()),
        "arms": arms,
        "contrasts": contrasts,
    }


def summarize(rows: list[dict], *, days=DAYS, trials=TRIALS) -> dict:
    """Count each selected board once within its decision, including repeated searches."""
    if (
        not isinstance(days, (tuple, list))
        or not days
        or not all(_day(d) for d in days)
        or list(days) != sorted(set(days))
        or type(trials) is not int
        or trials < 1
        or not isinstance(rows, list)
        or len(rows) != len(days) * trials
    ):
        raise ValueError("Expected a complete transfer schedule in chronological order")
    dates = {}
    for i, day in enumerate(days):
        block = rows[i * trials : (i + 1) * trials]
        for offset, row in enumerate(block):
            validate_row(row, day, offset)
        dates[day] = _scope(block)
    return {"overall": _scope(rows), "dates": dates}
