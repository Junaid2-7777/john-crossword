"""Aggregate exact counts for the retrospective eight-clue order comparison."""

from __future__ import annotations

from collections import defaultdict
from datetime import date
from itertools import accumulate
from math import comb, factorial

from creator.policy import distance
from creator.validation import LIMITS, WORD_COUNT
from solver.referee import PERSONAS

_N = WORD_COUNT
_ORDERS = factorial(_N)
_BINS = range(_N + 1)
_SIDES = ("learning", "fixed")


def _valid_histogram(values):
    return (
        isinstance(values, list)
        and len(values) == _N + 1
        and all(type(n) is int and 0 <= n <= _ORDERS for n in values)
    )


def _check_stops(first, scores, stops, attempts, limit):
    """Check that stopped scores and the attempt counts admit a common assignment."""
    # Until the first hit, none of the initial misses can change. A zero must
    # therefore start with exactly 'limit' of the initially incorrect slots.
    zero = comb(_N - first, limit) * factorial(limit) * factorial(_N - limit)
    if not scores[0] == stops[0] == attempts[limit] == zero:
        raise ValueError("Zero scores disagree with the initial proposals and miss limit")
    if any(attempts[:limit]) or any(attempts[i] % factorial(_N - i) for i in _BINS):
        raise ValueError("An untried suffix must count every permutation")
    # All short attempts stopped. Some full attempts also stopped on slot eight.
    final_stops = sum(stops) - sum(attempts[:-1])
    if not 0 <= final_stops <= attempts[-1]:
        raise ValueError("Inconsistent counts of early and final stops")
    by_length = list(accumulate([*attempts[:-1], final_stops]))
    assigned = 0
    for solved, count in enumerate(stops):
        # Without a stop all initial hits survive. Each gap around the hits
        # holds at most limit - 1 misses, including the final gap.
        if count > scores[solved] or (
            count < scores[solved] and (solved < first or (solved + 1) * limit <= _N)
        ):
            raise ValueError("Impossible stop or finish at this score")
        if not count:
            continue
        # A stop requires a final run of limit misses. Any missing initial
        # hits must be untried. Both endpoints increase with the score, so
        # the shortest remaining lengths can always be assigned first.
        earliest = solved + limit
        latest = min((solved + 1) * limit, _N - max(0, first - solved))
        if (
            earliest > latest
            or by_length[earliest - 1] > assigned
            or by_length[latest] < assigned + count
        ):
            raise ValueError("No matching attempt lengths for the stopped scores")
        assigned += count


def validate_board(board):
    """Validate compact histograms for all three readers in referee order."""
    if not isinstance(board, list) or len(board) != len(PERSONAS):
        raise ValueError("Expected one order distribution per reader")
    for who, row in zip(PERSONAS, board, strict=True):
        if not isinstance(row, list) or len(row) != 5:
            raise ValueError("Expected a score, initial hit count and three histograms")
        actual, first, scores, stops, attempts = row
        if any(type(n) is not int or n not in _BINS for n in (actual, first)):
            raise ValueError("Expected integer counts from zero through eight")
        if not all(_valid_histogram(values) for values in (scores, stops, attempts)):
            raise ValueError("Expected nine integer frequencies per histogram")
        if sum(scores) != _ORDERS or sum(attempts) != _ORDERS or not scores[actual]:
            raise ValueError("Every order, including the recorded one, must contribute")
        ceiling = max(i for i in _BINS if scores[i])
        # Any permutation of the initial hits, then later waves in one
        # successful order, then any suffix of misses must reach the maximum.
        if first > ceiling or scores[ceiling] < factorial(first) * factorial(_N - ceiling):
            raise ValueError("Initial hits disagree with the maximum score")
        if scores[_N] > first * factorial(_N - 1):
            raise ValueError("A perfect score must start with an initial hit")
        _check_stops(first, scores, stops, attempts, LIMITS[who])


def _outside(histogram):
    return sum(distance(i) * histogram[i] for i in _BINS)


class _Side:
    """Accumulate one creator over a collection of boards or just one reader."""

    def __init__(self):
        self.actual = [0] * (_N + 1)
        self.scores = [0] * (_N + 1)
        self.stops = [0] * (_N + 1)
        self.attempts = [0] * (_N + 1)
        self.pairs = self.actual_joint = self.joint_possible = self.joint_orders = 0
        self.no_order = self.every_order = self.low = self.high = 0
        self.first = self.ceiling = 0

    def add(self, rows):
        reached, joint = True, 1
        for actual, first, scores, stops, attempts in rows:
            self.actual[actual] += 1
            for i in _BINS:
                self.scores[i] += scores[i]
                self.stops[i] += stops[i]
                self.attempts[i] += attempts[i]
            self.first += first
            self.ceiling += max(i for i in _BINS if scores[i])
            in_range = scores[5] + scores[6]
            self.no_order += in_range == 0
            self.every_order += in_range == _ORDERS
            self.low += not any(scores[5:])
            self.high += not any(scores[:7])
            reached &= actual in (5, 6)
            # Independent orders for the readers on THIS board. Multiplying
            # rates after averaging across boards changes the question.
            joint *= in_range
        self.pairs += 1
        self.actual_joint += reached
        self.joint_possible += joint > 0
        self.joint_orders += joint

    def report(self):
        cases = sum(self.actual)
        orders = cases * _ORDERS
        joint_total = self.pairs * _ORDERS ** (cases // self.pairs)
        hits = sum(i * self.actual[i] for i in _BINS)
        actual, uniform = _outside(self.actual), _outside(self.scores)
        skipped = sum((_N - i) * self.attempts[i] for i in _BINS)
        return {
            "actual_histogram": self.actual.copy(),
            "score_histogram": self.scores.copy(),
            "stop_histogram": self.stops.copy(),
            "attempt_histogram": self.attempts.copy(),
            "actual_in_band": self.actual[5] + self.actual[6],
            "actual_distance_sum": actual,
            "actual_distance": actual / cases,
            "uniform_distance_sum": uniform,
            "uniform_distance": uniform / orders,
            "actual_joint": self.actual_joint,
            "joint_possible": self.joint_possible,
            "uniform_joint_numerator": self.joint_orders,
            "uniform_joint_denominator": joint_total,
            "uniform_joint_rate": self.joint_orders / joint_total,
            "no_order": self.no_order,
            "every_order": self.every_order,
            "order_dependent": cases - self.no_order - self.every_order,
            "low": self.low,
            "high": self.high,
            "first_wave": self.first,
            "crossing_hits": self.ceiling - self.first,
            "ceiling_hits": self.ceiling,
            "actual_hits": hits,
            "gap_to_max": self.ceiling - hits,
            "uniform_stop_rate": sum(self.stops) / orders,
            "uniform_early_stop_rate": sum(self.attempts[:-1]) / orders,
            "uniform_untried_sum": skipped,
            "uniform_untried": skipped / _ORDERS,
            "uniform_mean_untried": skipped / orders,
        }


def _pair():
    return {name: _Side() for name in _SIDES}


def _scope(pair):
    if not pair["learning"].pairs:
        raise ValueError("The order analysis requires at least one paired position")
    left, right = (pair[key].report() for key in _SIDES)
    cases = sum(left["actual_histogram"])
    return {
        "pairs": pair["learning"].pairs,
        "reader_cases": cases,
        "learning": left,
        "fixed": right,
        "actual_delta": (left["actual_distance_sum"] - right["actual_distance_sum"]) / cases,
        "uniform_delta": (left["uniform_distance_sum"] - right["uniform_distance_sum"])
        / (cases * _ORDERS),
    }


class Summary:
    """Weight each matched position once even if the two choices are identical."""

    def __init__(self):
        self._overall = _pair()
        self._readers = {who: _pair() for who in PERSONAS}
        self._dates = defaultdict(_pair)

    def add(self, day: str, learning: list, fixed: list) -> None:
        if not isinstance(day, str) or date.fromisoformat(day).isoformat() != day:
            raise ValueError("Expected a YYYY-MM-DD news date")
        validate_board(learning)
        validate_board(fixed)
        for side, board in zip(_SIDES, (learning, fixed), strict=True):
            self._overall[side].add(board)
            self._dates[day][side].add(board)
            for who, row in zip(PERSONAS, board, strict=True):
                self._readers[who][side].add([row])

    def report(self) -> dict:
        overall = _scope(self._overall)
        return {
            "orders_per_reader": _ORDERS,
            "pairs": overall["pairs"],
            "overall": overall,
            "readers": {who: _scope(pair) for who, pair in self._readers.items()},
            "dates": {day: _scope(pair) for day, pair in sorted(self._dates.items())},
        }


def _table(headers, rows):
    def line(values):
        return "| " + " | ".join(f"{v:,}" if isinstance(v, int) else v for v in values) + " |"

    return "\n".join([line(headers), line(["---"] + ["---:"] * (len(headers) - 1)), *map(line, rows)])


def _signed(change):
    if not change:
        return "0.00000"
    return f"{change:+.5f}" if abs(change) >= 0.00001 else f"{change:+.4g}"


def _finding(change):
    amount = abs(change)
    if not amount:
        return "both creators tied"
    words = f"{amount:.5f}" if amount >= 0.00001 else f"{amount:.4g}"
    direction = "closer to" if change < 0 else "farther from"
    return f"learning put the readers **{words} words {direction} the target** on average"


def _distances(groups):
    for label, group in groups:
        fixed, learned = group["fixed"], group["learning"]
        yield (
            label,
            group["pairs"],
            f"{fixed['actual_distance']:.5f}",
            f"{learned['actual_distance']:.5f}",
            _signed(group["actual_delta"]),
            f"{fixed['uniform_distance']:.5f}",
            f"{learned['uniform_distance']:.5f}",
            _signed(group["uniform_delta"]),
        )


def _joint(groups):
    for label, group in groups:
        fixed, learned = group["fixed"], group["learning"]
        yield (
            label,
            fixed["actual_joint"],
            learned["actual_joint"],
            fixed["joint_possible"],
            learned["joint_possible"],
            f"{fixed['uniform_joint_rate']:.3%}",
            f"{learned['uniform_joint_rate']:.3%}",
        )


def markdown(report: dict) -> str:
    """Render the measured direction and magnitude without selecting a favourable comparison."""
    overall = report["overall"]
    readers = [
        (who.removesuffix("_fan").replace("_", " ").capitalize(), report["readers"][who])
        for who in PERSONAS
    ]
    dates = sorted(report["dates"].items())
    total = [("All", overall)]
    fixed, learned = overall["fixed"], overall["learning"]
    sides = [
        (name + " · " + side, group[side])
        for name, group in readers + total
        for side in ("fixed", "learning")
    ]
    scores = [
        (
            i,
            fixed["actual_histogram"][i],
            learned["actual_histogram"][i],
            f"{fixed['score_histogram'][i] / _ORDERS:,.1f}",
            f"{learned['score_histogram'][i] / _ORDERS:,.1f}",
        )
        for i in _BINS
    ]
    possible = [
        (name, r["no_order"], r["low"], r["high"], r["order_dependent"], r["every_order"])
        for name, r in sides
    ]
    crossings = [
        (
            name,
            r["first_wave"],
            r["crossing_hits"],
            r["ceiling_hits"],
            r["actual_hits"],
            r["gap_to_max"],
            f"{r['uniform_stop_rate']:.3%}",
            f"{r['uniform_early_stop_rate']:.3%}",
            f"{r['uniform_untried']:,.1f}",
        )
        for name, r in sides
    ]
    return (
        "\n\n".join(
            [
                "# How much did clue order matter?",
                "The target is five or six correct entries per reader. "
                f"With the original order, {_finding(overall['actual_delta'])}. "
                f"With each of the {_ORDERS:,} clue orders equally likely, "
                f"{_finding(overall['uniform_delta'])}. Both comparisons use the same "
                f"**{report['pairs']:,} pairs** from rounds two through five.",
                "The [plan](order_plan.md) fixes the puzzle, reading list, evidence rules and miss limit "
                "for each play. Offering a clue later can give the reader an extra confirmed letter. "
                "That can change the proposed answer. Every order of the eight clues counts once, "
                "including every ordering of clues left untried after a stop.",
                "## Distance outside five or six solves",
                "A score of five or six costs zero words. Four or seven costs one word. Each reader and "
                "paired position has equal weight. Δ is learning minus fixed, in words per reader. "
                "Negative means closer. Played uses the original reader strategy. Uniform gives each "
                "order equal weight.",
                _table(
                    (
                        "Group",
                        "Pairs",
                        "Played fixed",
                        "Played learning",
                        "Δ played",
                        "Uniform fixed",
                        "Uniform learning",
                        "Δ uniform",
                    ),
                    _distances(total + readers + dates),
                ),
                "## Could all three readers hit the target together?",
                "Played counts boards where they did. Possible counts boards where each reader had at "
                "least one order that reached the target. Their orders can differ. Uniform uses the three "
                "individual chances of reaching the target on each board, multiplies them for independent "
                "orders, then averages over boards.",
                _table(
                    (
                        "News date",
                        "Played fixed",
                        "Played learning",
                        "Possible fixed",
                        "Possible learning",
                        "Uniform fixed",
                        "Uniform learning",
                    ),
                    _joint(total + dates),
                ),
                "## Which readers could reach the target?",
                "Each reader’s puzzles fall into three groups. The target is impossible, depends on the "
                "order or is reached in every order. Within the impossible group, Max < 5 counts boards "
                "where even the best score falls short. Min > 6 counts boards where every score is too high.",
                _table(
                    ("Reader · creator", "No order", "Max < 5", "Min > 6", "Some orders", "Every order"),
                    possible,
                ),
                f"Each creator contributes {overall['reader_cases']:,} reader scores. Uniform columns give "
                "the expected number at each score, keeping the same weight per reader and puzzle.",
                _table(
                    ("Solved", "Played fixed", "Played learning", "Uniform fixed", "Uniform learning"),
                    scores,
                ),
                "## Crossings and stops",
                "Initial counts correct proposals with no letters confirmed. Later counts additional hits "
                "that become available in successive waves of correct crossings. Together they give the "
                "maximum. Gap counts the difference from actual hits. A higher score can overshoot six. "
                "A favourable order identified in hindsight may have been hard to find during play.",
                _table(
                    (
                        "Reader · creator",
                        "Initial",
                        "Later",
                        "Maximum",
                        "Actual",
                        "Gap",
                        "Stop",
                        "Early",
                        "Untried",
                    ),
                    crossings,
                ),
                "The last three columns use uniform orders. Stop includes hitting the miss limit on the "
                "last slot. Early counts stops before slot eight. Untried gives the expected total number "
                "of slots left untouched across the matched positions.",
                "## Scope and reproduction",
                f"The {report['trials']:,} full-reading trials reuse the ten practice dates in the "
                f"[original comparison](breakdown.md). The scored positions cover "
                f"{report['distinct_boards']:,} distinct dated boards. Repeated choices count at their "
                "original frequency. These calculations supply no new training labels or news dates. "
                "They describe the fixed reader on these puzzles and cannot predict human behaviour.",
                "The [full tables](order_study.json) include exact frequencies by date and reader. "
                "The [compressed records](order_outcomes.jsonl.gz) preserve individual board distributions. "
                "Run `python -B -m tools.order_study --check` to recount the saved distributions. "
                "Run `python -B -m tools.order_study --check --replay` to repeat the complete calculation.",
                f"Study digest `{report['digest']}`",
            ]
        )
        + "\n"
    )
