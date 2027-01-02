"""Compare two ways of grouping headline evidence using only the fixed practice dates."""

from __future__ import annotations

import argparse
import json
from copy import deepcopy
from pathlib import Path
from time import monotonic

from creator import bank
from engine import suite
from engine.delivery import pretty, write
from engine.edition import Edition
from engine.library import DEVELOPMENT, LAYOUTS, Library
from news.edition import digest
from tools import report_files
from tools.benchmark_study import StudyLog

ROOT = Path(__file__).resolve().parents[1] / "docs" / "build"
BLOCKS = {"design": DEVELOPMENT[5:], "confirmation": DEVELOPMENT[:5]}
SCHEDULES = {
    "sampled": {"trials": 250, "refresh": 10, "sample_size": 16, "seed": 0},
    "complete": {"trials": 25, "refresh": 1, "sample_size": LAYOUTS, "seed": 0},
}


def prepare_model(clues: dict, revised: bool) -> dict:
    """Preserve every clue and answer. Only the partial headline tag changes."""
    result = deepcopy(clues)
    result.pop("digest")
    for entry in result["candidates"]:
        for variant in entry["variants"]:
            variant.pop("partial", None)
            if revised and bank.partial_hint(variant):
                variant["partial"] = True
    result["digest"] = digest(result)
    return result


def _side(scores):
    return {
        key: scores[key]
        for key in (
            "plays",
            "attempts",
            "mean_solved",
            "solved_histogram",
            "in_band",
            "in_band_rate",
            "all_in_band",
            "all_in_band_rate",
            "mean_distance",
            "mean_worst_distance",
            "loss",
            "gave_up",
            "early_stops",
            "early_stop_rate",
            "skipped",
            "blanks",
            "brier",
            "frozen_brier",
        )
    }


def _evidence(report):
    matched = report["matched"]
    return {
        "pairs": report["pairs"],
        "matched_pairs": matched["pairs"],
        "puzzles": report["unique_puzzles"],
        "answer_sets": report["unique_answer_sets"],
        "actual_plays": report["actual_plays"],
        "actual_attempts": report["actual_attempts"],
        "construction": report["construction"],
        "changed": matched["changed"],
        "improved": matched["improved"],
        "regressed": matched["regressed"],
        "tied": matched["tied"],
        "mean_distance_delta": matched["mean_distance_delta"],
        "adaptive": _side(matched["adaptive"]),
        "control": _side(matched["control"]),
        "calibration_all_rounds": report["calibration"]["adaptive"]["cells"],
        "rounds": [
            {k: row["adaptive"][k] for k in ("days", "mean_distance", "in_band", "all_in_band")}
            for row in report["rounds"]
        ],
    }


def _once(editions, settings):
    inputs, draws = {}, []
    attempts = 0

    def check(row):
        nonlocal attempts
        # Reused control traces are only one execution.
        attempts += row["adaptive"]["attempts"]
        if row["changed"]:
            attempts += row["control"]["attempts"]
        cycle = row["search"]["offset"]
        key = (cycle, row["date"])
        if key not in inputs:
            edition = editions[row["round"] - 1].for_search(cycle)
            manifest = edition.manifest
            if row["manifest_digest"] != manifest["digest"]:
                raise ValueError("Search changed while measuring the two conditions")
            # The geometry, eligible clue counts and sample order must match.
            # A difficulty tag legitimately changes pool and decision digests.
            inputs[key] = digest(
                [
                    manifest["edition_digest"],
                    manifest["article_ids"],
                    manifest["answers"],
                    manifest["layout_seed"],
                    manifest["layout"],
                    manifest.get("fallback"),
                    [(k, edition.pool._layouts[k].combinations) for k in edition.pool._keys],
                ]
            )
        draws.append(
            [row["date"], cycle, row["selection_seed"], row["layout_count"], row["combination_count"]]
        )

    report = suite.run([editions], on_pair=check, **settings)
    report["actual_attempts"] = attempts
    return _evidence(report), digest([sorted(inputs.items()), draws])


def _measure(library: Library, days, revised, progress=print):
    editions = []
    for date in days:
        day = library.day(date)
        clues = prepare_model(day.bank, revised)
        editions.append(Edition(day.pack, clues, **library.settings))
    outcomes = {}
    for mode, settings in SCHEDULES.items():
        start = monotonic()
        stats, match = _once(editions, settings)
        a = stats["adaptive"]
        progress(
            f"{mode}  {stats['actual_plays']} plays  distance {a['mean_distance']:.4f}  "
            f"all three {a['all_in_band_rate']:.1%}  early {a['early_stop_rate']:.1%}  "
            f"Brier {a['brier']:.4f}  {monotonic() - start:.1f} s"
        )
        outcomes[mode] = {"geometry_and_draws": match, **stats}
    return outcomes


def decide(original, revised) -> dict:
    """Use the predeclared criteria. A difference in sampling invalidates the comparison."""
    for mode in SCHEDULES:
        if (
            original[mode]["geometry_and_draws"] != revised[mode]["geometry_and_draws"]
            or original[mode]["construction"] != revised[mode]["construction"]
        ):
            raise ValueError("The two arms had different layout searches or samples")
    first, second = (arm["sampled"]["adaptive"] for arm in (original, revised))
    tests = {
        "lower_mean_distance": second["mean_distance"] < first["mean_distance"],
        "lower_brier": second["brier"] < first["brier"],
        "all_three_guard": first["all_in_band"] - second["all_in_band"] <= first["plays"] // 150,
        "early_stop_guard": second["early_stops"] - first["early_stops"] <= first["plays"] // 100,
        "full_search_guard": revised["complete"]["adaptive"]["mean_distance"]
        <= original["complete"]["adaptive"]["mean_distance"],
    }
    return {"criteria": tests, "preferred": "five" if all(tests.values()) else "four"}


def study(block: str, progress=print) -> dict:
    days = BLOCKS[block]
    library = Library(allowed_days=days)
    if library.days != days:
        raise ValueError(f"Missing development data for {block}")
    library.verify_inputs(days, rebuild=True)
    inputs = {d: library.day(d).bank["digest"] for d in days}
    report = {
        "block": block,
        "days": list(days),
        "schedules": SCHEDULES,
        "four_rate_banks": {d: prepare_model(library.day(d).bank, False)["digest"] for d in days},
        "five_rate_banks": {d: prepare_model(library.day(d).bank, True)["digest"] for d in days},
    }
    for label in ("four", "five"):
        progress(f"{block} · {label} active groups")
        report[label] = _measure(library, days, label == "five", progress=progress)
    report["comparison"] = decide(report["four"], report["five"])
    if block == "confirmation":
        previous = json.loads((ROOT / "learning_design.json").read_bytes())
        if previous["comparison"] != decide(previous["four"], previous["five"]):
            raise ValueError("Inconsistent decision from the first practice block")
        report["prior_decision"] = previous["comparison"]["preferred"]
    fresh = Library(allowed_days=days)
    if fresh.code != library.code or {d: fresh.day(d).bank["digest"] for d in days} != inputs:
        raise ValueError("A development clue bank changed during the study")
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("block", choices=BLOCKS)
    action = parser.add_mutually_exclusive_group()
    action.add_argument(
        "--write", action="store_true", help="save new evidence without replacing a report"
    )
    action.add_argument("--check", action="store_true", help="compare saved evidence with a fresh run")
    args = parser.parse_args()
    with StudyLog("learning_study", vars(args), enabled=__name__ == "__main__") as log:
        log.result = _execute(args, log=log)


def _execute(args, *, log=None):
    path = ROOT / f"learning_{args.block}.json"
    result = study(args.block)
    if log is not None:
        log.result = result
    print(result["comparison"])
    if args.write:
        write(path, pretty(result))
    if args.check and not report_files.matches_json(path, result):
        raise ValueError(f"Result differs from {path.name}")
    print(f"Study digest  {digest(result)}")
    return result


if __name__ == "__main__":
    main()
