"""Measure continued learning across ten consecutive practice dates on the registered engine."""

from __future__ import annotations

import argparse
import re
from collections import Counter
from time import monotonic
from typing import NamedTuple

from creator import policy
from creator.validation import WORD_COUNT
from engine.library import DEVELOPMENT, ROOT, Library
from engine.stop_counts import validate
from news.acquire import canonical, save
from news.edition import digest
from solver.referee import PERSONAS
from tools.benchmark_study import StudyLog

ENGINE = "f356b6163c73f22fce7983e0849e39114ec86253b3fb3496228d2e4453ca3f4a"
SEARCH = {"layout_limit": 256, "layout_seed": 0, "max_nodes": 50_000}
TRIALS = 256
DOCS = ROOT / "docs" / "build"
ARMS = {"A": "Continue", "B": "Freeze after five", "C": "Restart", "D": "Keep priors"}
CONTRASTS = {"AB": 7, "AC": 7, "BD": 6}


class _Observation(NamedTuple):
    board: tuple[str, str]
    answers: tuple[str, ...]
    solved: tuple[int, ...]
    attempts: int
    gave_up: int
    early: int

    @property
    def distance(self):
        return sum(map(policy.distance, self.solved))


def _play(edition, manifest, states, step, totals):
    """Seal every decision first. Only identical choices within this date and trial share play."""
    choices = {arm: edition.select(state, seed=0, sample_size=None) for arm, state in states.items()}
    for arm, choice in choices.items():
        selection = choice["selection"]
        if (
            choice["manifest_digest"] != manifest["digest"]
            or choice["pool_digest"] != manifest["pool_digest"]
            or choice["sample_digest"] != choices["A"]["sample_digest"]
            or selection["state"] != states[arm]
            or selection["seed"] != 0
            or selection["sample_size"] is not None
            or selection["layout_count"] != manifest["pool"]["layout_count"]
            or selection["combination_count"] != manifest["pool"]["combination_count"]
        ):
            raise ValueError("Every choice must use its own state and the same complete pool")
    if step == 6 and (choices["A"] != choices["B"] or choices["C"] != choices["D"]):
        raise ValueError("Day six must match within each starting state")

    traces, observations = {}, {}
    for arm, choice in choices.items():
        key = choice["id"]
        if key not in traces:
            label = f"practice-ten-{manifest['layout_seed']}-{step}-{arm}"
            plays = edition.play(choice, puzzle_id=label, isolated=False)["puzzle"]["plays"]
            traces[key] = plays
            observations[key] = _Observation(
                (manifest["date"], key),
                tuple(sorted(w["answer"] for w in choice["words"])),
                tuple(p["words_solved"] for p in plays),
                sum(len(p["attempts"]) for p in plays),
                sum(p["gave_up"] for p in plays),
                sum(len(p["attempts"]) < WORD_COUNT for p in plays),
            )
            totals["actual_plays"] += len(plays)
            totals["actual_attempts"] += observations[key].attempts
    outcomes = {arm: observations[choice["id"]] for arm, choice in choices.items()}
    for arm in ("A", "C"):
        if arm in states:
            choice = choices[arm]
            states[arm], _ = policy.update(states[arm], choice, traces[choice["id"]])
    return outcomes, digest([manifest["date"], choices, traces, states])


def _search(manifest, date, offset, totals, exceptions):
    if manifest["date"] != date or manifest["layout_seed"] != offset or manifest["budget"] != "full":
        raise ValueError("Changed search schedule or reading budget")
    totals["searches"] += 1
    totals["layouts"] += manifest["pool"]["layout_count"]
    totals["combinations"] += manifest["pool"]["combination_count"]
    event = {"date": date, "offset": offset}
    # A failed refresh retains its base pool's metadata. Count only the new search here.
    if reuse := manifest.get("reuse"):
        if offset == 0 or reuse["source_seed"] != 0:
            raise ValueError("A failed refresh must reuse the base search")
        attempt = reuse["failure"]
        event["reused_seed"] = reuse["source_seed"]
        totals["reused_pools"] += 1
    elif fallback := manifest.get("fallback"):
        attempt = fallback
        event["tier"] = fallback["tier"]
        totals["fallback_pools"] += 1
    else:
        totals["nodes"] += manifest["layout"]["nodes"]
        return
    totals["nodes"] += attempt["total_nodes"]
    exceptions.append({**event, "reason": attempt["reason"], "nodes": attempt["total_nodes"]})


def _trial(editions, offset, totals, exceptions):
    states = {"A": policy.initial_state()}
    rows, seals = [], []
    for step, (date, base) in enumerate(zip(DEVELOPMENT, editions, strict=True), 1):
        if step == 6:
            # policy.update returns fresh checkpoints. B keeps the shared prefix unchanged.
            states.update(B=states["A"], C=policy.initial_state(), D=policy.initial_state())
        edition = base.for_search(offset)
        manifest = edition.manifest
        _search(manifest, date, offset, totals, exceptions)
        outcomes, seal = _play(edition, manifest, states, step, totals)
        rows.append(outcomes)
        seals.append(seal)
    return rows, digest([offset, seals])


def _unique(items):
    return {
        "unique_puzzles": len({item.board for item in items}),
        "unique_answer_sets": len({item.answers for item in items}),
    }


def _scores(items):
    scores = Counter(n for item in items for n in item.solved)
    plays = scores.total()
    return {
        "puzzles": len(items),
        "plays": plays,
        "mean_distance": sum(item.distance for item in items) / plays,
        "joint": sum(item.distance == 0 for item in items),
        "below": sum(n for score, n in scores.items() if score < 5),
        "in_band": scores[5] + scores[6],
        "above": scores[7] + scores[8],
        "solved_histogram": [scores[i] for i in range(WORD_COUNT + 1)],
        "skipped": plays * WORD_COUNT - sum(item.attempts for item in items),
        **_unique(items),
    }


def _paired(rows, first, second):
    pairs = [(row[first], row[second]) for row in rows]
    deltas = [a.distance - b.distance for a, b in pairs]
    return {
        "pairs": len(pairs),
        "changed": sum(a.board != b.board for a, b in pairs),
        "closer": sum(d < 0 for d in deltas),
        "tie": deltas.count(0),
        "worse": sum(d > 0 for d in deltas),
        "mean_distance_delta": sum(deltas) / (len(PERSONAS) * len(pairs)),
        "joint_delta": sum((a.distance == 0) - (b.distance == 0) for a, b in pairs),
    }


def _summarize(days):
    def window(start, end):
        return [row for day in DEVELOPMENT[start - 1 : end] for row in days[day]]

    def scores(rows):
        return {arm: _scores([row[arm] for row in rows]) for arm in rows[0]}

    contrasts = {}
    for pair, start in CONTRASTS.items():
        contrasts[pair] = {
            **_paired(window(start, 10), *pair),
            "by_date": {day: _paired(days[day], *pair) for day in DEVELOPMENT[start - 1 :]},
        }
    return {
        **_unique([item for row in window(1, 10) for item in row.values()]),
        "shared_1_5": scores(window(1, 5))["A"],
        "days_6_10": scores(window(6, 10)),
        "days_7_10": scores(window(7, 10)),
        "by_date": {date: scores(rows) for date, rows in days.items()},
        "contrasts": contrasts,
    }


def _scores_by_day(rows):
    """Omit the answer set, retain every decision including duplicates."""
    return [
        {
            arm: [item.board[1], *item.solved, item.attempts, item.gave_up, item.early]
            for arm, item in row.items()
        }
        for row in rows
    ]


def trial_counts(table):
    """Check ten days of eligible outcomes and count each shared play only once."""
    if not isinstance(table, list) or len(table) != len(DEVELOPMENT):
        raise ValueError("Expected ten daily score records")
    plays = attempts = 0
    for step, row in enumerate(table, 1):
        if not isinstance(row, dict) or set(row) != ({"A"} if step <= 5 else set(ARMS)):
            raise ValueError("Wrong policy names for the day")
        if step == 6 and (row["A"] != row["B"] or row["C"] != row["D"]):
            raise ValueError("Unexpected split on the first day after the shared history")
        seen = {}
        for values in row.values():
            if (
                not isinstance(values, list)
                or len(values) != 7
                or not isinstance(values[0], str)
                or not re.fullmatch("[a-f0-9]{64}", values[0])
            ):
                raise ValueError("Invalid ten-day choice or outcome")
            key = values[0]
            validate(values[1:4], *values[4:])
            if key in seen:
                if values != seen[key]:
                    raise ValueError("Identical choices have different scores")
            else:
                seen[key] = values
                plays += len(PERSONAS)
                attempts += values[4]
    return plays, attempts


def study(progress=print, *, checkpoint=None):
    start = monotonic()
    if tuple(f"2026-12-{n}" for n in range(11, 21)) != DEVELOPMENT:
        raise ValueError("Expected the ten December practice dates")
    library = Library(allowed_days=DEVELOPMENT)
    if library.code["digest"] != ENGINE or library.settings != SEARCH or library.days != DEVELOPMENT:
        raise ValueError("Expected the registered engine, settings and all ten practice dates")
    progress("Verifying practice editions and clue banks")
    library.verify_inputs(DEVELOPMENT, rebuild=True)
    identity = library.identity(DEVELOPMENT)
    editions = [library.edition(day, budget="full") for day in DEVELOPMENT]
    totals = Counter(fallback_pools=0, reused_pools=0)
    days = {day: [] for day in DEVELOPMENT}
    exceptions, hashes, scores = [], [], []
    for offset in range(TRIALS):
        prior = totals["actual_plays"], totals["actual_attempts"]
        rows, seal = _trial(editions, offset, totals, exceptions)
        table = _scores_by_day(rows)
        played, attempted = trial_counts(table)
        if prior != (totals["actual_plays"] - played, totals["actual_attempts"] - attempted):
            raise ValueError("Ten-day scores do not match the number of plays or attempts")
        scores.append(digest(table))
        hashes.append(seal)
        for day, row in zip(DEVELOPMENT, rows, strict=True):
            days[day].append(row)
        if checkpoint is not None:
            checkpoint(
                offset + 1, TRIALS, totals["actual_plays"], totals["actual_attempts"], seal, table
            )
        if offset == 0 or (offset + 1) % 8 == 0 or offset + 1 == TRIALS:
            progress(
                f"{offset + 1}/{TRIALS} trials  {totals['actual_plays']:,} reader plays  "
                f"{monotonic() - start:.1f} s"
            )
    if Library(allowed_days=DEVELOPMENT).identity(DEVELOPMENT) != identity:
        raise ValueError("Engine or practice inputs changed during the study")
    return {
        "engine": ENGINE,
        "identity": identity,
        "dates": list(DEVELOPMENT),
        "trials": TRIALS,
        "settings": {**SEARCH, "budget": "full", "selection_seed": 0, "sample_size": None},
        "arms": ARMS,
        "trial_hashes_by_offset": hashes,
        "score_table_digest": digest(scores),
        "search_exceptions": exceptions,
        **totals,
        **_summarize(days),
    }


def markdown(report):
    contrasts = report["contrasts"]
    lines = [
        "# What changes after five learning rounds?",
        "",
        "The [assignment](../contract.md) specifies five learning rounds. The creator can keep updating "
        "its five hit rates. In a group with `n` hits and misses including the priors, the next attempt "
        "has weight `1 / (n + 1)`. Skipped words add no evidence.",
        "",
        "This separate test reuses the same ten practice dates, 11–20 December 2026, in every trial. "
        "The grid searches are correlated. These practice scores have no official standing and cannot "
        "establish the best training length for new dates.",
        "",
        "Every trial starts with the original estimates. One creator learns from each of the first five "
        "puzzles. On day six A continues learning, B holds the day-five estimates, C starts learning "
        "again from the priors and D keeps the priors fixed. Only A and C update from then on, each "
        "from its own readers’ attempts.",
        "",
        "## Matched outcomes",
        "",
        "The target is five or six of eight for every reader. Distance counts words outside that range, "
        "averaged over readers. A joint success means all three reach the target on the same puzzle.",
        "",
    ]
    for key, baseline in (("AB", "freezing after five updates"), ("AC", "starting over")):
        change = contrasts[key]["mean_distance_delta"]
        direction = "lowered" if change < 0 else "raised"
        effect = f"{direction} mean distance by {abs(change):.4f} words per reader"
        if change == 0:
            effect = "left mean distance unchanged"
        lines.append(f"On days 7–10, continued learning {effect} relative to {baseline}.")
    lines.extend(
        [
            "",
            "A and B choose the same puzzle on day six. So do C and D. The first extra update can "
            "affect day seven. B and D measure how the first five updates transfer from day six onward.",
            "",
            "Differences subtract the second policy from the first. A negative distance change favours "
            "the first. "
            "Closer, tied and worse count pairs by the total distance across the three readers. Ties "
            "include unchanged puzzles.",
            "",
            "| Days | Policies | Pairs | Changed puzzles | Closer | Tied | Worse | Distance Δ | Joint Δ |",
            "| --- | --- | --- | --- | --- | --- | --- | --- | --- |",
        ]
    )
    for pair, start in CONTRASTS.items():
        c = contrasts[pair]
        lines.append(
            f"| {start}–10 | {pair[0]} − {pair[1]} | {c['pairs']:,} | {c['changed']:,} | "
            f"{c['closer']:,} | {c['tie']:,} | {c['worse']:,} | {c['mean_distance_delta']:+.4f} | "
            f"{c['joint_delta']:+,} |"
        )
    lines.extend(
        [
            "",
            "## Scores by policy",
            "",
            "Below, in range and above count reader scores. Skipped words received no attempt.",
            "",
            "| Days | Policy | Distance | Joint / puzzles | Below | In range | Above | Skipped words |",
            "| --- | --- | --- | --- | --- | --- | --- | --- |",
        ]
    )
    for start in (7, 6):
        for arm, name in ARMS.items():
            s = report[f"days_{start}_10"][arm]
            lines.append(
                f"| {start}–10 | {arm} · {name} | {s['mean_distance']:.4f} | "
                f"{s['joint']:,} / {s['puzzles']:,} | {s['below']:,} | {s['in_band']:,} | "
                f"{s['above']:,} | {s['skipped']:,} |"
            )
    lines.extend(
        [
            "",
            "## Differences by date",
            "",
            "Each cell gives the change in mean distance followed by the change in joint successes.",
            "",
            "| December | A − B | A − C | B − D |",
            "| --- | --- | --- | --- |",
        ]
    )
    for date in report["dates"][5:]:
        cells = []
        for pair in CONTRASTS:
            c = contrasts[pair]["by_date"].get(date)
            cells.append(f"{c['mean_distance_delta']:+.4f} / {c['joint_delta']:+,}" if c else "—")
        lines.append(f"| {date[-2:]} | " + " | ".join(cells) + " |")
    lines.extend(
        [
            "",
            "## How to reproduce the counts",
            "",
            f"One worker ran {report['trials']} trials with search offsets 0–{report['trials'] - 1}, "
            "one offset across all ten dates per trial. The registered engine used full news, every "
            "retained layout and selection seed zero. Each day it sealed all choices before play and "
            "shared identical plays only within that date and trial.",
            "",
            f"The {report['searches']:,} searches used {report['fallback_pools']:,} fallback pools "
            f"and reused {report['reused_pools']:,} base pools after failed refreshes. Readers played "
            f"{report['actual_plays']:,} times and made {report['actual_attempts']:,} attempts. Across "
            f"all ten days there were {report['unique_puzzles']:,} distinct dated puzzles and "
            f"{report['unique_answer_sets']:,} distinct unordered answer sets.",
            "",
            "Run `python -B -m tools.ten_day_study --check` to replay and compare both files. "
            "Use `--write` to regenerate them. "
            "The [JSON](ten_day.json) includes score histograms, search exceptions and one SHA-256 "
            "digest per offset covering all choices, observed plays and resulting states in date order.",
            "",
        ]
    )
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--write", action="store_true", help="generate both practice reports")
    action.add_argument("--check", action="store_true", help="replay and compare both reports")
    args = parser.parse_args()
    with StudyLog("ten_day_study", vars(args), enabled=__name__ == "__main__") as log:
        log.result = _execute(args, log.ten_day_trial, log=log)


def _execute(args, checkpoint, *, log=None):
    report = study(progress=lambda text: print(text, flush=True), checkpoint=checkpoint)
    if log is not None:
        log.result = report
    for name, data in (
        ("ten_day.json", canonical(report) + b"\n"),
        ("ten_day.md", markdown(report).encode()),
    ):
        path = DOCS / name
        if args.write:
            save(path, data)
        elif path.read_bytes().replace(b"\r\n", b"\n") != data:
            raise SystemExit(f"Replay differs from {name}")
    print(f"Study digest  {digest(report)}")
    return report


if __name__ == "__main__":
    main()
