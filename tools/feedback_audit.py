"""Measure how sensitive four training choices are to one earlier outcome."""

from __future__ import annotations

import argparse
import json
from collections import Counter
from itertools import pairwise

from creator import policy
from engine import decision, delivery, feedback, formal, history
from engine.library import ROOT, Library
from news.acquire import canonical
from news.edition import digest
from tools.benchmark_study import StudyLog

REPORT = ROOT / "docs" / "build" / "feedback_audit.json"
LABELS = {
    "full_direct": "Full article · direct",
    "full_indirect": "Full article · indirect",
    "headline_direct": "Headline · strong",
    "headline_indirect": "Headline · low",
    "headline_partial": "Headline · partial",
}


def _confirm(book, earlier, row, result):
    """Rebuild from individual plays without using the trace's group totals."""
    selection = row["choice"]["selection"]
    attempts = []
    for prior in earlier:
        answers = {w["id"]: w["answer"] for w in prior["puzzle"]["words"]}
        for play in prior["puzzle"]["plays"]:
            forecast = prior["choice"]["forecast"][play["persona"]]
            for attempt in play["attempts"]:
                slot = attempt["word"]
                attempts.append((forecast["cells"][slot], answers[slot] == attempt["guess"]))
    omitted = {(o["cell"], o["hit"]): o for o in result["omissions"]}
    if len(omitted) != len(result["omissions"]) or Counter(attempts) != {
        k: v["count"] for k, v in omitted.items()
    }:
        raise ValueError("The grouped removals differ from attempted slots")
    for index, action in enumerate(attempts):
        state = policy.initial_state()
        state["round"] = len(earlier)
        for j, (cell, hit) in enumerate(attempts):
            if j != index:
                state["counts"][cell][int(not hit)] += 1
        expected = omitted[action]
        choice = book.select(state, seed=selection["seed"], sample_size=selection["sample_size"])
        if (
            policy.rates(state)[action[0]] != expected["rate"]
            or choice["sample_digest"] != row["choice"]["sample_digest"]
            or choice["id"] != expected["pick"]["id"]
            or choice["loss"] != expected["pick"]["loss"]
        ):
            raise ValueError("Removing one actual outcome gave a different selection")


def _counts(changes):
    return {
        "tested": sum(c["count"] for c in changes),
        **{
            key: sum(c["count"] for c in changes if c[key])
            for key in ("changed", "grid_changed", "back_to_control")
        },
    }


def _round(book, earlier, row):
    trace = feedback.trace(book, earlier, row)
    points = trace["checkpoints"]
    _confirm(book, earlier, row, points[-1])
    path = [point["pick"]["id"] for point in points]
    initial, selected = path[0], path[-1]
    boards = trace["boards"]
    changes = []
    for change in points[-1]["omissions"]:
        pick = change["pick"]["id"]
        changes.append(
            {
                **change,
                "changed": pick != selected,
                "grid_changed": boards[pick]["grid"] != boards[selected]["grid"],
                "back_to_control": pick != selected and pick == initial,
            }
        )
    subsets = decision.alternatives(book, row)["smallest"]
    return {
        "date": row["date"],
        "round": row["round"],
        "sample_digest": trace["sample_digest"],
        "selections": [c["pick"] for c in points],
        "smallest": [
            [cell for j, cell in enumerate(policy.CELLS) if mask & (1 << j)] for mask in subsets
        ],
        "path_changes": sum(a != b for a, b in pairwise(path)),
        "omissions": changes,
        **_counts(changes),
    }


def build(library, training):
    formal.verify(training)
    if training["kind"] != "training":
        raise ValueError("Use the completed training report")
    rows = [{"header": history.header(r), **r} for r in training["rounds"]]
    decisions = [_round(library.edition(rows[i]["date"]), rows[:i], rows[i]) for i in range(1, 5)]
    changes = [c for r in decisions for c in r["omissions"]]
    overall = _counts(changes)
    if overall["tested"] != sum((5 - r["round"]) * r["metrics"]["attempts"] for r in rows):
        raise ValueError("Expected one removal per earlier attempt and later decision")
    first = next((r["round"] for r in rows if r["comparison"]["changed"]), None)
    report = {
        "training_digest": training["digest"],
        "first_changed": first,
        "decisions": decisions,
        "overall": overall,
        "groups": {cell: _counts([c for c in changes if c["cell"] == cell]) for cell in policy.CELLS},
        "outcomes": {
            name: _counts([c for c in changes if c["hit"] == hit])
            for name, hit in (("hit", True), ("miss", False))
        },
    }
    return {**report, "digest": digest(report)}


def _path(row):
    # A return to an earlier choice reuses its original label.
    letters = {}
    return " → ".join(letters.setdefault(p["id"], chr(65 + len(letters))) for p in row["selections"])


def _line(label, values):
    return (
        f"| {label} | {values['tested']} | {values['changed']} | {values['grid_changed']} | "
        f"{values['back_to_control']} |"
    )


def markdown(report):
    totals = report["overall"]
    header = [
        "| Group | Tested | Choice changed | Grid changed | Back to control |",
        "| --- | ---: | ---: | ---: | ---: |",
    ]
    rows = report["decisions"]
    return "\n".join(
        [
            "# How much can a single guess matter?",
            "",
            "Every row uses the [original training decisions](../../submission/improvement.md). "
            "The starting rates must reproduce the control. The actual earlier attempts must reproduce "
            "the learning choice. No alternative receives a new play.",
            "",
            "## Which earlier update changed the choice?",
            "",
            "Each date has its own set of puzzles. A is that date’s control. Each arrow adds one earlier "
            "round of feedback without changing the date being tested. A new letter means a new selection, "
            "including a change in wording. A repeated letter means exactly the same selection.",
            "",
            "| Decision | News date | Choices in order, starting at zero updates | Changes |",
            "| --- | --- | --- | ---: |",
            *(f"| Round {r['round']} | {r['date']} | {_path(r)} | {r['path_changes']} |" for r in rows),
            "",
            "## What if the counts lost one observation?",
            "",
            f"Leaving out one previous hit or miss changed the selected puzzle in **{totals['changed']} "
            f"of {totals['tested']}** comparisons. In {totals['grid_changed']} the grid changed. "
            "Back to control counts changes that exactly restored the original fixed choice.",
            "",
            "Each attempt enters once for every later decision. A round-one attempt enters four times. "
            "A round-five attempt has no later training puzzle. A blank counts as a miss. Skips never enter.",
            "",
            *header,
            *(_line(f"Round {r['round']} · {r['date']}", r) for r in rows),
            _line("All decisions", totals),
            "",
            *header,
            *(_line(LABELS[cell], report["groups"][cell]) for cell in policy.CELLS),
            "",
            *header,
            _line("Hit", report["outcomes"]["hit"]),
            _line("Miss", report["outcomes"]["miss"]),
            "",
            "The five estimates depend only on counts. Omitting any hit in a given group therefore has "
            "the same effect for this decision. We kept all other guesses fixed, even those made later. "
            "These comparisons describe a selection rule. They cannot tell us how the readers would have "
            "played a different history, or which selection was more enjoyable.",
            "",
            "In **Learning → Trace feedback**, inspect a previous round, the exact reader step and its "
            "effect on the later choice. Use **Try the rates** to turn whole groups on and off. "
            "See the [plan](feedback_plan.md) and [recorded alternatives](feedback_audit.json). "
            "Run `python -B -m tools.feedback_audit --check` to verify every omission individually.",
            "",
        ]
    )


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--write", action="store_true")
    group.add_argument("--check", action="store_true")
    args = parser.parse_args(argv)
    with StudyLog("feedback_audit", vars(args), enabled=__name__ == "__main__") as log:
        library = Library()
        training = delivery._reference(library, "training")
        report = build(library, training)
        log.result = report
        article = REPORT.with_suffix(".md")
        content = markdown(report).encode()
        if args.write:
            delivery.write(REPORT, delivery.pretty(report))
            delivery.write(article, content)
        if (
            canonical(json.loads(REPORT.read_bytes())) != canonical(report)
            or article.read_bytes().replace(b"\r\n", b"\n") != content
        ):
            raise ValueError("Saved feedback measurements differ from the original decisions")
        print("PASS", report["digest"])


if __name__ == "__main__":
    main()
