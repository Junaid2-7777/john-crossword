"""Explain paired scores and forecast error in C's full-reading practice archive."""

from __future__ import annotations

import argparse
import json
import math
from collections import Counter

from creator import policy
from engine import delivery, history, jobs
from engine.library import DEVELOPMENT, Library
from news.acquire import canonical
from news.edition import digest
from solver.referee import PERSONAS
from tools import scale_report as scale
from tools.benchmark_study import StudyLog

LABELS = {
    "full_direct": "Full text, direct",
    "full_indirect": "Full text, indirect",
    "headline_direct": "Headline, strong",
    "headline_partial": "Headline, partial",
    "headline_indirect": "Headline, low",
}


def _source(record, package):
    """Bind the exact public archive, its ordered record digests and the registered summary."""
    scale._validate(record, "registered")
    run = record["runs"]["full"]
    meta = package["meta"]
    days = run["coverage"]["days"]
    banks = [(day, days[day]["bank_digest"]) for day in DEVELOPMENT]
    identity = digest([record["engine"], record["search"], banks])
    if (
        package["format"] != 2
        or package["digest"] != run["bundle_digest"]
        or meta["id"] != run["id"]
        or meta["identity"] != identity
        or record["identity"] != identity
        or canonical(meta["config"]) != canonical(run["config"])
        or canonical(meta["summary"]) != canonical(run["summary"])
        or (meta["total"], meta["plays"], meta["attempts"])
        != (run["pairs"], run["plays"], run["attempts"])
        or scale._records(package) != run["records_digest"]
    ):
        raise ValueError("The practice archive differs from the registered full-reading run")
    return {
        "run": run["id"],
        "engine": record["engine"],
        "reader": record["reader"],
        "identity": identity,
        "content_digest": record["content_digest"],
        "bundle_digest": package["digest"],
        "records_digest": run["records_digest"],
        "config": run["config"],
    }


def _add_score(counts, side, score):
    counts[side + "_below"] += score < 5
    counts[side + "_above"] += score > 6
    counts[side + "_shortfall"] += max(0, 5 - score)
    counts[side + "_excess"] += max(0, score - 6)


def _scores(counts, plays):
    result = {"plays": plays}
    for side in ("adaptive", "control"):
        below, above, short, excess = (
            counts[side + "_" + k] for k in ("below", "above", "shortfall", "excess")
        )
        result[side] = {
            "below": below,
            "in_band": plays - below - above,
            "above": above,
            "shortfall": short,
            "excess": excess,
            "mean_distance": (short + excess) / plays,
        }
    a, c = result["adaptive"], result["control"]
    change = a["shortfall"] - c["shortfall"] + a["excess"] - c["excess"]
    return {**result, "distance_change": change, "mean_distance_delta": change / plays}


def _pairs(counts):
    return {
        **_scores(counts, counts["pairs"] * len(PERSONAS)),
        **{k: counts[k] for k in ("pairs", "changed", "joint_gained", "joint_lost", "joint_both")},
    }


def _decisions(headers, matched):
    by_day = {day: Counter() for block in scale.BLOCKS for day in block[1:]}
    readers = {who: Counter() for who in PERSONAS}
    for row in headers:
        if row["round"] == 1:
            continue
        counts = by_day[row["date"]]
        counts["pairs"] += 1
        counts["changed"] += row["changed"]
        a, c = row["scores"], row["control_scores"]
        for who in PERSONAS:
            for side, value in (("adaptive", a[who]), ("control", c[who])):
                _add_score(counts, side, value)
                _add_score(readers[who], side, value)
        joint_a = all(n in (5, 6) for n in a.values())
        joint_c = all(n in (5, 6) for n in c.values())
        counts["joint_gained"] += joint_a and not joint_c
        counts["joint_lost"] += joint_c and not joint_a
        counts["joint_both"] += joint_a and joint_c

    total = _pairs(sum(by_day.values(), Counter()))
    if (
        total["pairs"] != matched["pairs"]
        or total["changed"] != matched["changed"]
        or total["mean_distance_delta"] != matched["mean_distance_delta"]
        or any(d["pairs"] * len(by_day) != total["pairs"] for d in by_day.values())
    ):
        raise ValueError("Unbalanced dates or inconsistent matched totals")
    for side, unique in (("adaptive", "joint_gained"), ("control", "joint_lost")):
        if (
            total["joint_both"] + total[unique] != matched[side]["all_in_band"]
            or total[side]["in_band"] != matched[side]["in_band"]
            or total[side]["mean_distance"] != matched[side]["mean_distance"]
        ):
            raise ValueError("Inconsistent joint or individual scores")

    dates = {day: _pairs(counts) for day, counts in by_day.items()}
    omitted = {}
    for day, values in dates.items():
        change = total["distance_change"] - values["distance_change"]
        omitted[day] = change / (total["plays"] - values["plays"])
    return {
        "overall": total,
        "dates": dates,
        "readers": {who: _scores(t, total["pairs"]) for who, t in readers.items()},
        "without_date": omitted,
        "without_date_range": [min(omitted.values()), max(omitted.values())],
    }


def _contributions(summary):
    """Round one cancels in the numerator. Only reached slots in rounds 2–5 divide it."""
    calibration = summary["calibration"]
    a, f = (calibration[side]["cells"] for side in ("adaptive", "frozen"))
    priors = policy.rates(policy.initial_state())
    if set(a) != set(f) or set(a) != set(priors):
        raise ValueError("Missing or unexpected forecast groups")
    matched = summary["matched"]
    denominator = matched["adaptive"]["attempts"]
    if not 0 < denominator <= summary["adaptive"]["attempts"]:
        raise ValueError("Invalid number of matched attempts")
    groups = {}
    for name, prior in priors.items():
        current, fixed = a[name], f[name]
        n, hits = current["attempts"], current["hits"]
        if (n, hits) != (fixed["attempts"], fixed["hits"]) or not 0 <= hits <= n:
            raise ValueError("The two forecasts must use the same attempts and hits")
        x, y = current["brier"], fixed["brier"]
        delta = 0.0
        if n:
            expected = (hits * (1 - prior) ** 2 + (n - hits) * prior**2) / n
            if not 0 <= x <= 1 or not math.isclose(y, expected, abs_tol=1e-10):
                raise ValueError("Invalid group error or starting forecast")
            delta = n * (x - y) / denominator
        elif x is not None or y is not None:
            raise ValueError("Empty groups must have undefined Brier scores")
        groups[name] = {
            "attempts_all_rounds": n,
            "hits_all_rounds": hits,
            "initial_brier_all_rounds": y,
            "updated_brier_all_rounds": x,
            "contribution": delta,
        }
    scores = summary["adaptive"]
    if sum(g["attempts_all_rounds"] for g in groups.values()) != scores["attempts"] or sum(
        g["hits_all_rounds"] for g in groups.values()
    ) != sum(n * frequency for n, frequency in enumerate(scores["solved_histogram"])):
        raise ValueError("Calibration does not cover the adaptive attempts")
    total = math.fsum(g["contribution"] for g in groups.values())
    if not math.isclose(total, matched["brier_delta"], rel_tol=0, abs_tol=1e-10):
        raise ValueError("Group contributions do not recover the paired Brier change")
    return {"groups": groups, "matched_attempts": denominator, "brier_delta": matched["brier_delta"]}


def study():
    record = json.loads((scale.DOCS / "scale_registered.json").read_bytes())
    library = Library(allowed_days=DEVELOPMENT)
    if (
        library.code["digest"] != scale.REGISTERED
        or library.code["files"]["solver/reader.py"] != scale.READER
    ):
        raise ValueError("Use the registered engine and reader")
    package = jobs.read_bundle(library, "ref-" + scale._key("full"))
    source = _source(record, package)
    summary = package["meta"]["summary"]
    report = {
        "format": 1,
        "source": source,
        **_decisions(history.reference_headers(package), summary["matched"]),
        "forecast": _contributions(summary),
    }
    return {**report, "digest": digest(report)}


def _score_columns(row):
    a, c = row["adaptive"], row["control"]
    return [
        f"{c['mean_distance']:.4f}",
        f"{a['mean_distance']:.4f}",
        f"{row['mean_distance_delta']:+.4f}",
        f"{a['below'] - c['below']:+,}",
        f"{a['above'] - c['above']:+,}",
    ]


def describe(report):
    config = report["source"]["config"]
    total = report["overall"]
    rows = []
    for day, scores in report["dates"].items():
        rows.append(
            [
                day[-2:],
                *_score_columns(scores),
                f"{scores['joint_gained']:,}",
                f"{scores['joint_lost']:,}",
                f"{report['without_date'][day]:+.4f}",
            ]
        )
    lower, upper = report["without_date_range"]
    a, c = total["adaptive"], total["control"]
    forecast = report["forecast"]
    rates = [
        [
            label,
            f"{g['attempts_all_rounds']:,}",
            f"{g['hits_all_rounds']:,}",
            f"{g['contribution']:+.6f}",
        ]
        for name, label in LABELS.items()
        for g in [forecast["groups"][name]]
    ]
    headers = ["Fixed", "Learning", "Δ distance", "Δ below 5", "Δ above 6"]
    return "\n\n".join(
        [
            "# Where the practice scores changed",
            f"On the [C run](scale_registered.md) with full reading, the creators chose different "
            f"puzzles on **{total['changed']:,} of {total['pairs']:,}** paired decisions after round one. "
            f"Learning gained **{total['joint_gained']:,}** joint successes and lost "
            f"**{total['joint_lost']:,}**. Both succeeded on {total['joint_both']:,} pairs. "
            "A joint success puts all three readers at five or six solves on the same board.",
            f"This descriptive analysis reuses ten December 2026 practice dates. Each of "
            f"{config['trials']:,} five-day trials started fresh on 11 or 16 December. The first "
            "choices matched by design. Each remaining date contributes "
            f"{total['pairs'] // len(rows):,} pairs, including unchanged choices. "
            f"Practice sampled up to {config['sample_size']} layouts at a time. Formal selection "
            "considers every retained layout. Repeated news and readers limit what this can say "
            "about new dates or human solvers.",
            "## Which side of the target moved?",
            f"Mean distance changed by **{total['mean_distance_delta']:+.4f}** words per reader. "
            f"Across {total['plays']:,} reader comparisons the shortfall below five changed by "
            f"{a['shortfall'] - c['shortfall']:+,} words and the excess above six by "
            f"{a['excess'] - c['excess']:+,} words. Their sum divided by reader comparisons gives the mean change.",
            "Fixed and Learning show mean words outside the target. Δ means learning minus fixed. "
            "Negative distance changes favour learning. The last two columns count changes in "
            "the number of reader scores on either side of the target.",
            scale._table(
                ["Reader", *headers],
                [
                    [
                        who.removesuffix("_fan").replace("_", " ").capitalize(),
                        *_score_columns(report["readers"][who]),
                    ]
                    for who in PERSONAS
                ],
            ),
            "## How much did any one date matter?",
            "Gains count boards where only the learning choice achieved joint success. "
            "Losses count the reverse. The final column recomputes the overall distance change "
            "after excluding that date’s scores. The original learning history stays intact.",
            scale._table(["Dec", *headers, "Gains", "Losses", "Δ without date"], rows),
            f"Omitting each scored date in turn gives **{lower:+.4f} to {upper:+.4f}** words per reader. "
            "This range describes sensitivity to score weighting. It provides no confidence interval. "
            "Each date always occupied the same round, so date and learning stage are inseparable.",
            "## Which forecasts changed the error?",
            f"The paired Brier change was **{forecast['brier_delta']:+.6f}** across "
            f"{forecast['matched_attempts']:,} attempted slots in rounds 2–5. Both sets of "
            "probabilities score the same attempts on the learning boards. Blanks count as misses. "
            "Skipped slots supply no label. Negative contributions reduce prediction error.",
            scale._table(
                ["Reading and hint", "Attempts, rounds 1–5", "Hits, rounds 1–5", "Contribution"], rates
            ),
            "The [calibration summaries](suite.md#reading-the-numbers) cover all five rounds. "
            "Within each group, subtract the initial mean squared error from the updated error. "
            "Multiply by that group’s attempts, then divide by the total attempted slots in "
            "rounds 2–5. Round one contributes zero "
            "to every numerator because both forecasts started alike. The unrounded contributions "
            "sum to the paired change. They describe forecast error on reached clues. They cannot "
            "attribute a better puzzle choice to any one rate.",
            "## Reproduce offline",
            "Run `python -B -m tools.learning_breakdown --check` at the repository root. "
            "The [tool](../../tools/learning_breakdown.py) checks the public full-reading index "
            "against [C’s recorded identity and summary](scale_registered.json), reads both scores "
            "from each header and uses the exported calibration groups. It runs no players. "
            "The [breakdown](breakdown.json) includes the source digests and unrounded results.\n",
        ]
    )


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument(
        "--write", action="store_true", help="save the analysis without replacing prior work"
    )
    mode.add_argument("--check", action="store_true", help="verify both saved outputs")
    args = parser.parse_args(argv)
    try:
        with StudyLog("learning_breakdown", vars(args), enabled=__name__ == "__main__") as log:
            log.result = _execute(args, log=log)
    except (LookupError, OSError, TypeError, ValueError) as exc:
        parser.error(str(exc))


def _execute(args, *, log=None):
    report = study()
    if log is not None:
        log.result = report
    files = {"breakdown.json": delivery.pretty(report), "breakdown.md": describe(report).encode()}
    for name, data in files.items():
        path = scale.DOCS / name
        if args.write:
            delivery.write(path, data)
        elif path.read_bytes().replace(b"\r\n", b"\n") != data:
            raise ValueError(f"Recomputed analysis differs from {name}")
    print("PASS", report["digest"])
    return report


if __name__ == "__main__":
    main()
