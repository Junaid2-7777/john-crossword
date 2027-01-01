"""Exact matched comparisons with one fixed test date at every update depth."""

from __future__ import annotations

import re
from collections import Counter
from datetime import date
from itertools import combinations, permutations
from math import comb, factorial, perm
from typing import NamedTuple

from creator.policy import distance
from creator.validation import LIMITS, WORD_COUNT
from solver.referee import PERSONAS

_READERS = range(len(PERSONAS))
_HEX = re.compile("[0-9a-fA-F]{64}")


class _Board(NamedTuple):
    day: str
    choice: str
    scores: tuple[int, ...]
    attempts: tuple[int, ...]


def _triplet(values):
    return (
        isinstance(values, (list, tuple))
        and len(values) == len(PERSONAS)
        and all(type(i) is int for i in values)
    )


def _prepare(days, layers, boards):
    if (
        not isinstance(days, (list, tuple))
        or not 1 <= len(days) <= 10
        or any(not isinstance(d, str) or date.fromisoformat(d).isoformat() != d for d in days)
        or len(set(days)) != len(days)
    ):
        raise ValueError("Expected distinct YYYY-MM-DD dates from the practice schedule")
    if not isinstance(layers, (list, tuple)) or not 1 <= len(layers) <= min(len(days), 6):
        raise ValueError("Reserve one test date and supply zero through five updates")
    for length, layer in enumerate(layers, 1):
        if not isinstance(layer, (list, tuple)) or len(layer) != perm(len(days), length):
            raise ValueError("A layer must cover every ordered prefix and test date")
    if not isinstance(boards, (list, tuple)) or not boards:
        raise ValueError("Missing sequence outcomes")
    result = []
    seen = {}
    for raw in boards:
        if not isinstance(raw, dict):
            raise ValueError("Expected a board record")
        day, choice, scores, attempts = (raw.get(k) for k in ("day", "choice", "scores", "attempts"))
        if day not in days or not isinstance(choice, str) or not _HEX.fullmatch(choice):
            raise ValueError("Invalid board date or choice digest")
        if not _triplet(scores) or not _triplet(attempts):
            raise ValueError("Expected a score and attempt count for each reader")
        for who, hits, tried in zip(PERSONAS, scores, attempts, strict=True):
            limit = LIMITS[who]
            # An early exit needs a final streak of misses. Each earlier gap
            # can hold at most limit - 1 misses, even if the last slot is tried.
            if (
                not 0 <= hits <= tried <= WORD_COUNT
                or tried > (hits + 1) * limit
                or (tried < WORD_COUNT and tried < hits + limit)
            ):
                raise ValueError("Impossible score and attempt count for this reader")
        board = _Board(day, choice.lower(), tuple(scores), tuple(attempts))
        if seen.setdefault((day, board.choice), board) != board:
            raise ValueError("A repeated dated puzzle has inconsistent results")
        result.append(board)
    return result


def _prefix_counts(days, layers, boards):
    """Count adjacent choices by the number of legal continuations of each prefix."""
    n, depth = len(days), len(layers) - 1
    counts = []
    previous = {}
    for k, layer in enumerate(layers):
        # k training dates and the test date are unavailable for later training.
        weight = perm(n - k - 1, depth - k)
        current = {}
        pairs = Counter()
        for key, index in zip(permutations(range(n), k + 1), layer, strict=True):
            if type(index) is not int or not 0 <= index < len(boards):
                raise ValueError("Invalid sequence board index")
            if boards[index].day != days[key[-1]]:
                raise ValueError("The board must use the held-out date at every depth")
            # Remove the latest training date, leaving the same test date last.
            prior = previous[key[:-2] + key[-1:]] if k else None
            pairs[prior, index] += weight
            if k < depth:
                current[key] = index
        previous = current
        counts.append(pairs)
    return counts


def _enumerate(size, layers, boards, expected):
    """Visit every complete schedule, independently ranking each held-out query."""
    depth = len(layers) - 1
    direct = [Counter() for _ in layers]
    lower = [(1 << i) - 1 for i in range(size)]
    groups = choices_changed = scores_changed = joint_changed = 0
    range_sum = max_range = 0
    for test in range(size):
        available = [i for i in range(size) if i != test]
        for training in combinations(available, depth):
            groups += 1
            choices, scores = set(), set()
            for order in permutations(training):
                prior = None
                rank = used = 0
                for k, layer in enumerate(layers):
                    # Each prefix has (size - k) children in lexicographic order.
                    # Count only unused dates smaller than the requested child.
                    offset = rank * (size - k)
                    position = offset + test - (used & lower[test]).bit_count()
                    index = layer[position]
                    direct[k][prior, index] += 1
                    prior = index
                    if k < depth:
                        day = order[k]
                        rank = offset + day - (used & lower[day]).bit_count()
                        used |= 1 << day
                final = boards[prior]
                choices.add(final.choice)
                scores.add(final.scores)
            losses = [sum(map(distance, triple)) for triple in scores]
            low, high = min(losses), max(losses)
            choices_changed += len(choices) > 1
            scores_changed += len(scores) > 1
            joint_changed += low == 0 < high
            range_sum += high - low
            max_range = max(max_range, high - low)
    # Adjacent choice frequencies determine every score, miss, skip and change,
    # including the held-out date. Compare them before rounding or grouping.
    if groups != size * comb(size - 1, depth) or direct != expected:
        raise ValueError("Weighted prefixes disagree with explicit schedule enumeration")
    return {
        "groups": groups,
        "orders_per_group": factorial(depth),
        "choice_changed": choices_changed,
        "scores_changed": scores_changed,
        "joint_changed": joint_changed,
        "mean_range": range_sum / (groups * len(PERSONAS)),
        "max_range": max_range / len(PERSONAS),
    }


def _rows(size):
    return [
        {
            "updates": k,
            "schedules": 0,
            "reader_cases": 0,
            "distance_sum": 0,
            "joint": 0,
            "below": 0,
            "in_band": 0,
            "above": 0,
            "skipped": 0,
            "changed": 0,
            "closer": 0,
            "tied": 0,
            "worse": 0,
        }
        for k in range(size)
    ]


def _add(row, board, prior, readers, weight):
    row["schedules"] += weight
    row["reader_cases"] += len(readers) * weight
    loss = previous = 0
    for i in readers:
        score = board.scores[i]
        loss += distance(score)
        row["below" if score < 5 else "above" if score > 6 else "in_band"] += weight
        row["skipped"] += (WORD_COUNT - board.attempts[i]) * weight
        if prior is not None:
            previous += distance(prior.scores[i])
    row["distance_sum"] += loss * weight
    if not loss:
        row["joint"] += weight
    if prior is not None:
        if board.choice != prior.choice:
            row["changed"] += weight
        row["closer" if loss < previous else "worse" if loss > previous else "tied"] += weight


def summarize(days, layers, boards) -> dict:
    """Keep the held-out date constant, including identical successive puzzle choices."""
    choices = _prepare(days, layers, boards)
    steps = len(layers)
    schedules = perm(len(days), steps)
    counts = _prefix_counts(days, layers, choices)
    order_effect = _enumerate(len(days), layers, choices, counts)
    overall = _rows(steps)
    dates = {day: _rows(steps) for day in days}
    readers = {who: _rows(steps) for who in PERSONAS}
    for k, edges in enumerate(counts):
        for (before, after), weight in edges.items():
            board = choices[after]
            prior = choices[before] if before is not None else None
            _add(overall[k], board, prior, _READERS, weight)
            _add(dates[board.day][k], board, prior, _READERS, weight)
            for i, who in enumerate(PERSONAS):
                _add(readers[who][k], board, prior, (i,), weight)
    for scope in (overall, *readers.values(), *dates.values()):
        for row in scope:
            row["distance"] = row["distance_sum"] / row["reader_cases"]
    return {
        "schedules": schedules,
        "scored_positions": schedules * steps,
        "prefix_positions": sum(map(len, layers)),
        "overall": overall,
        "dates": dates,
        "readers": readers,
        "order_effect": order_effect,
    }


def _table(headers, rows):
    def line(values):
        return "| " + " | ".join(f"{v:,}" if isinstance(v, int) else v for v in values) + " |"

    return "\n".join([line(headers), line(["---"] + ["---:"] * (len(headers) - 1)), *map(line, rows)])


def _delta(rows):
    return (rows[-1]["distance_sum"] - rows[0]["distance_sum"]) / rows[0]["reader_cases"]


def _signed(change):
    return f"{change:+.6f}" if change else "0.000000"


def _counts(items, *, single=False):
    headers = ["Updates", "Distance"]
    if not single:
        headers.append("Joint")
    headers.extend(("Below", "In range", "Above", "Untried", "Changed", "Closer", "Tied", "Worse"))
    values = []
    for label, rows in items:
        for row in rows:
            k = row["updates"]
            line = [f"{label} · {k}" if label else k, f"{row['distance']:.6f}"]
            if not single:
                line.append(row["joint"])
            line.extend(row[field] for field in ("below", "in_band", "above", "skipped"))
            line.extend(row[field] if k else "—" for field in ("changed", "closer", "tied", "worse"))
            values.append(line)
    if items[0][0]:
        headers[0] = "Reader · updates" if single else "Date · updates"
    return _table(headers, values)


def markdown(report: dict) -> str:
    """Explain all matched checkpoints and order effects without selecting an order."""
    rows = report["overall"]
    depth = len(rows) - 1
    readers = [
        (who.removesuffix("_fan").replace("_", " ").capitalize(), report["readers"][who])
        for who in PERSONAS
    ]
    dates = sorted(report["dates"].items())
    schedules = report["schedules"]
    held_out = schedules // len(dates)
    training = schedules // (len(dates) - depth)
    effect = report["order_effect"]
    groups = effect["groups"]
    changes = [_delta(series) for _, series in dates]
    order_counts = [
        ("Chosen puzzle", effect["choice_changed"]),
        ("Three scores", effect["scores_changed"]),
        ("All three in range", effect["joint_changed"]),
    ]
    return (
        "\n\n".join(
            [
                "# How much did each update change the scores?",
                f"With the initial rates, the readers averaged **{rows[0]['distance']:.6f} words** outside "
                f"the target of five or six correct entries. After {depth} updates the average was "
                f"**{rows[-1]['distance']:.6f}**. The change was **{_signed(_delta(rows))}** words per reader. "
                "A negative change means closer to the target.",
                f"Each of the **{schedules:,} schedules** kept one test date out of training. We scored that "
                f"same date before training and after each update on a different date. Each test date occurs "
                f"{held_out:,} times at every step. Each reader’s permitted text and the creator’s puzzle "
                "options stayed fixed for that date.",
                "## What happened at each step?",
                f"Each row covers {rows[0]['reader_cases']:,} reader scores. Scores of four and seven cost "
                "one word each. **Joint** counts puzzles where all three readers scored five or six. "
                "Below, in range and above count individual scores. Untried counts entries left after a stop.",
                _counts([("", rows)]),
                "The last four columns compare with the previous step on the same schedule. Changed counts "
                "schedules where the puzzle changed. Closer, tied and worse compare total distance across "
                "the three readers. "
                "A new puzzle can still tie. At zero updates there is no previous choice.",
                "## Does training order matter?",
                f"We grouped schedules with the same test date and the same set of {depth} training dates. "
                f"In each of the **{groups:,} groups** we compared the final outcome across all "
                f"{effect['orders_per_group']:,} orders of those dates. A group counts once if any orders "
                "differ on that measure.",
                _table(
                    ("What changed", "Groups", "Share"),
                    [(label, value, f"{value / groups:.2%}") for label, value in order_counts],
                ),
                "Within each group, subtract the smallest mean distance from the largest. These ranges "
                f"averaged **{effect['mean_range']:.6f}** words per reader. The largest range was "
                f"**{effect['max_range']:.6f}**. Changing date order can change the puzzles seen during "
                "training and therefore the feedback available for later choices.",
                "## Which test dates moved closer?",
                f"From zero to {depth} updates, mean distance fell on {sum(x < 0 for x in changes)} "
                f"of the {len(dates)} dates, "
                f"stayed unchanged on {changes.count(0)} and rose on {sum(x > 0 for x in changes)}. "
                "Each numbered column gives mean distance after that many updates. Δ compares the final "
                "column with zero updates.",
                _table(
                    ("Test date", *range(depth + 1), "Δ"),
                    [
                        (day, *(f"{r['distance']:.6f}" for r in series), _signed(_delta(series)))
                        for day, series in dates
                    ],
                ),
                "<details>\n<summary>All score and change counts by test date</summary>\n\n"
                + _counts(dates)
                + "\n\n</details>",
                "## How did each reader fare?",
                f"At each step, the three readers faced the same puzzle on each of the {schedules:,} "
                "schedules. In range counts one reader’s successes. Closer, tied and worse compare that "
                "reader’s distance alone.",
                _counts(readers, single=True),
                "## What the counts represent",
                f"The [plan](sequence_plan.md) uses all {training:,} ordered training sequences and every "
                f"remaining date as a test. The {report['scored_positions']:,} scored positions share "
                f"{report['prefix_positions']:,} distinct combinations of a training prefix and a test date. "
                "We weighted each by its number of legal continuations and checked the counts for every "
                "pair of successive choices against a separate enumeration of complete schedules.",
                f"The engine used {report['distinct_boards']:,} distinct dated puzzles, "
                f"{report['actual_plays']:,} reader plays and {report['actual_attempts']:,} attempts. "
                "Identical puzzles share their results. Test scores never update that schedule’s creator.",
                "The dates can be out of calendar order. All comparisons reuse the same practice news "
                "and one fixed search per date. This limits conclusions about new dates and human readers. "
                "The [ten-day comparison](ten_day.md) follows calendar order. The [formal evaluation]"
                "(release.md) uses separate dates.",
                "## Reproduce offline",
                "Run `python -B -m tools.sequence_study --check` to recount the [saved choices]"
                "(sequence_table.jsonl.gz) and compare the [tables](sequence_study.json). "
                "Run `python -B -m tools.sequence_study --check --replay` to repeat the selection, "
                "reader play and updates.",
                f"Uncompressed table SHA-256 `{report['table_digest']}`",
            ]
        )
        + "\n"
    )
