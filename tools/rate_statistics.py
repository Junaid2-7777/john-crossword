"""Stream the 32 settings of each decision into exact, additive score tables."""

from __future__ import annotations

from collections import Counter, defaultdict
from datetime import date as Date
from math import factorial

from creator import policy
from creator.validation import WORD_COUNT
from solver.referee import PERSONAS

_N = len(PERSONAS)
_SLOTS = _N * WORD_COUNT
_RATES = len(policy.CELLS)
_MASKS = 1 << _RATES
_ORDERS = factorial(_RATES)
_COUNTERS = ("distance", "below", "in_band", "above", "joint", "changed", "closer", "tied", "worse")


def validate(date: str, groups: list[int], outcomes: list[list[int]]) -> None:
    """Check one compact decision before inspecting or accumulating its boards."""
    if not isinstance(date, str) or Date.fromisoformat(date).isoformat() != date:
        raise ValueError("Expected a YYYY-MM-DD decision date")
    validate_outcomes(groups, outcomes)


def validate_outcomes(groups, outcomes):
    """Check the outcome data shared by the ledger and the score archive."""
    if not isinstance(groups, list) or len(groups) != _MASKS:
        raise ValueError("Expected one board index per rate setting")
    seen = 0
    for group in groups:
        if type(group) is not int or not 0 <= group <= seen:
            raise ValueError("Number boards consecutively in order of first use")
        if group == seen:
            seen += 1
    if not isinstance(outcomes, list) or len(outcomes) != seen:
        raise ValueError("Expected one outcome per distinct board")
    for row in outcomes:
        if not isinstance(row, list) or len(row) != _N + 3 or any(type(v) is not int for v in row):
            raise ValueError("Expected integer scores, attempt count and stop counts")
        scores = row[:_N]
        attempts, gave_up, early = row[_N:]
        if (
            any(not 0 <= score <= WORD_COUNT for score in scores)
            or not sum(scores) <= attempts <= _SLOTS
            or not 0 <= early <= gave_up <= _N
            or (early > 0) != (attempts < _SLOTS)
        ):
            raise ValueError("Inconsistent board scores, attempts or stops")


def _shares(masks):
    """Signed change summed over orders. Divide each by 120 times the play count."""
    distances = [item["distance"] for item in masks]
    shares = {}
    for index, cell in enumerate(policy.CELLS):
        bit = 1 << index
        change = 0
        for mask, before in enumerate(distances):
            if mask & bit:
                continue
            # Any order within the preceding set, then this rate, then any suffix.
            k = mask.bit_count()
            orders = factorial(k) * factorial(_RATES - k - 1)
            change += orders * (distances[mask | bit] - before)
        shares[cell] = change
    if sum(shares.values()) != _ORDERS * (distances[-1] - distances[0]):
        raise ValueError("Rate contributions do not sum to the observed distance change")
    return shares


def _table(size=_N):
    keys = _COUNTERS if size == 1 else (*_COUNTERS, "skipped")
    return [dict.fromkeys(keys, 0) for _ in range(_MASKS)]


def _count(row, size, distance, fixed, below, above, changed):
    row["distance"] += distance
    row["below"] += below
    row["above"] += above
    row["in_band"] += size - below - above
    row["joint"] += distance == 0
    row["changed"] += changed
    row["closer" if distance < fixed else "worse" if distance > fixed else "tied"] += 1


def _scope(decisions, size, masks):
    return {
        "decisions": decisions,
        "plays": decisions * size,
        "masks": [row.copy() for row in masks],
        "shares": _shares(masks),
    }


class Totals:
    """Each mask represents the same decisions, even if several chose one board."""

    def __init__(self):
        self._counts = Counter()
        self._dates = defaultdict(_table)
        self._readers = {who: _table(1) for who in PERSONAS}

    def add(self, date: str, groups: list[int], outcomes: list[list[int]]) -> None:
        """Add one choice set. Outcome rows follow PERSONAS, then attempts, stops and early stops."""
        validate(date, groups, outcomes)
        distances = [tuple(map(policy.distance, row[:_N])) for row in outcomes]
        fixed = distances[0]
        baseline = sum(fixed)
        self._counts[date] += 1
        daily = self._dates[date]
        for mask, group in enumerate(groups):
            row = outcomes[group]
            values = distances[group]
            below = above = 0
            for i, reader in enumerate(self._readers.values()):
                low, high = row[i] < 5, row[i] > 6
                below += low
                above += high
                _count(reader[mask], 1, values[i], fixed[i], low, high, group != 0)
            _count(daily[mask], _N, sum(values), baseline, below, above, group != 0)
            # Only the combined attempt count is available for a board.
            daily[mask]["skipped"] += _SLOTS - row[_N]

    def summary(self) -> dict:
        """Snapshot all scopes. Decisions and plays are per setting, before any sharing."""
        total = _table()
        dates = {}
        for day, count in sorted(self._counts.items()):
            daily = self._dates[day]
            dates[day] = _scope(count, _N, daily)
            for combined, row in zip(total, daily, strict=True):
                for key, value in row.items():
                    combined[key] += value
        n = self._counts.total()
        return {
            "overall": _scope(n, _N, total),
            "dates": dates,
            "readers": {who: _scope(n, 1, table) for who, table in self._readers.items()},
        }
