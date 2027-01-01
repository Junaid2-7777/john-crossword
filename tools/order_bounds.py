"""Check which practice comparisons hold for every attainable clue order, without new plays."""

from __future__ import annotations

import gzip
import json
import math
from collections import Counter
from hashlib import sha256

from engine.library import ROOT
from news.edition import digest
from tools.benchmark_study import StudyLog

_ORDERS = math.factorial(8)
_DISTANCE = (5, 4, 3, 2, 1, 0, 0, 1, 2)
_SIDES = ("learning", "fixed")
_CLASSES = ("always_learning", "learning_or_tie", "tie", "either", "fixed_or_tie", "always_fixed")


def classify(left, right, identical=False):
    """Compare two closed ranges of attainable total distances, lower is better."""
    if identical:
        return "tie"
    best = left[0] - right[1]
    worst = left[1] - right[0]
    if worst < 0:
        return "always_learning"
    if best > 0:
        return "always_fixed"
    if best == worst == 0:
        return "tie"
    if worst == 0:
        return "learning_or_tie"
    if best == 0:
        return "fixed_or_tie"
    return "either"


def _board(readers):
    if len(readers) != 3:
        raise ValueError("Three reader distributions required")
    lo = hi = actual = expected = 0
    joint = 1
    for score, _, hist, _, _ in readers:
        if (
            len(hist) != 9
            or not all(type(n) is int and n >= 0 for n in hist)
            or sum(hist) != _ORDERS
            or not 0 <= score <= 8
            or hist[score] == 0
        ):
            raise ValueError("Invalid or unreachable reader score")
        possible = [_DISTANCE[i] for i, n in enumerate(hist) if n]
        lo += min(possible)
        hi += max(possible)
        actual += _DISTANCE[score]
        expected += sum(d * n for d, n in zip(_DISTANCE, hist, strict=True))
        joint *= hist[5] + hist[6]
    return (lo, hi), {
        "actual_distance_sum": actual,
        "uniform_distance_sum": expected,
        "actual_joint": int(actual == 0),
        "joint_possible": int(joint > 0),
        "uniform_joint_numerator": joint,
        "uniform_joint_denominator": _ORDERS**3,
    }


def recount(lines, report):
    """Independently sum the score histograms by paired position, including reused boards."""
    file_digest = sha256()
    boards, seen = [], set()
    counts = dict.fromkeys(_CLASSES, 0)
    totals = {side: Counter() for side in _SIDES}
    trials = identical = 0
    for line in lines:
        file_digest.update(line)
        number, _, pairs, fresh = json.loads(line)
        trials += 1
        if number != trials or len(pairs) != 4:
            raise ValueError("Expected four post-update pairs per consecutive trial")
        for date, choice, _, _, _, histograms in fresh:
            if (date, choice) in seen:
                raise ValueError("Repeated board definition")
            seen.add((date, choice))
            interval, values = _board(histograms)
            boards.append((date, interval, values))
        for a, b in pairs:
            if not 0 <= a < len(boards) or not 0 <= b < len(boards) or boards[a][0] != boards[b][0]:
                raise ValueError("Unknown board or a comparison across dates")
            counts[classify(boards[a][1], boards[b][1], a == b)] += 1
            identical += a == b
            for side, index in zip(_SIDES, (a, b), strict=True):
                totals[side].update(boards[index][2])
    pairs = sum(counts.values())
    if (
        not trials
        or trials != report["trials"]
        or pairs != report["pairs"]
        or len(boards) != report["distinct_boards"]
        or file_digest.hexdigest() != report["table_digest"]
    ):
        raise ValueError("Incorrect counts or unrecognized practice table")
    for side in _SIDES:
        if any(n != report["overall"][side][k] for k, n in totals[side].items()):
            raise ValueError("Direct sums do not match the order report")
    return {
        "table_digest": file_digest.hexdigest(),
        "trials": trials,
        "pairs": pairs,
        "distinct_boards": len(boards),
        "identical": identical,
        "classes": counts,
        "aggregates": {side: dict(values) for side, values in totals.items()},
    }


def main():
    docs = ROOT / "docs" / "build"
    with StudyLog("order_bounds", {"check": True}, enabled=__name__ == "__main__") as log:
        report = json.loads((docs / "order_study.json").read_bytes())
        original = report.pop("digest")
        if original != digest(report) or report["trials"] != 10_000:
            raise ValueError("Expected the complete practice order study")
        with gzip.open(docs / "order_outcomes.jsonl.gz") as lines:
            log.result = recount(lines, report)
        print(json.dumps(log.result, indent=2))


if __name__ == "__main__":
    main()
