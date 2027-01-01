"""Recount the initial and updated probabilities of five or six solves on the same boards."""

from __future__ import annotations

import argparse
import json

from engine import delivery, followup, formal
from engine.library import AUDIT, ROOT, Library
from engine.target_forecast import evaluate
from news.acquire import canonical
from news.edition import digest
from tools import protocol
from tools.benchmark_study import StudyLog

REPORT = ROOT / "docs" / "build" / "target_forecast.json"
_READERS = {
    "sports_fan": "Sports",
    "entertainment_fan": "Entertainment",
    "current_affairs_fan": "Current affairs",
}


def build(training, audit, finals):
    formal.verify(training)
    followup.verify(audit, training)
    formal.verify(finals)
    if (
        finals["training_digest"] != training["digest"]
        or finals["training_days"] != training["days"]
        or finals["initial_state"] != training["frozen_state"]
    ):
        raise ValueError("The finals did not use the fifth training update")
    records = {"training": training, "audit": audit, "finals": finals}
    payload = {
        "sources": {k: r["digest"] for k, r in records.items()},
        "forecasts": {k: evaluate(r) for k, r in records.items()},
    }
    return {**payload, "digest": digest(payload)}


def _published(library):
    training, finals = delivery.originals(library)
    audit = delivery._reference(library, "audit")
    if tuple(audit["days"]) != AUDIT:
        raise ValueError("Unexpected follow-up dates")
    delivery.compare_files(training, finals)
    for report in (training, audit, finals):
        proof = library.data / "results" / f"proof-{report['kind']}.json"
        if canonical(json.loads(proof.read_bytes())) != canonical(protocol.expected_receipt(report)):
            raise ValueError("The proof receipt differs from the saved report")
    return build(training, audit, finals)


def _summary(name, row):
    return (
        f"| {name} | {row['plays']} | {row['in_band']} | {row['all_in_band']} | "
        f"{row['initial_error']:.6f} | {row['updated_error']:.6f} | {row['delta']:+.6f} |"
    )


def _detail(date):
    for who, label in _READERS.items():
        r = date["readers"][who]
        yield (
            f"| {date['date']} | {label} | {r['solved']} | {r['attempts']} | "
            f"{r['initial']:.2%} | {r['updated']:.2%} | "
            f"{'Yes' if r['outcome'] else 'No'} |"
        )


def markdown(result):
    rows = result["forecasts"]
    finals = rows["finals"]
    change = finals["delta"]
    direction = "lower" if change < 0 else "higher" if change > 0 else "unchanged"
    heading = [
        "| News | Plays | Scores in range | All three | Initial error | Updated error | Change |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    return "\n".join(
        [
            "# Could the creator predict who would solve five or six words?",
            "",
            f"All three readers reached the target together on **{finals['all_in_band']} of 3 puzzles**. "
            f"Across the three final dates **{finals['in_band']} of 9 scores** were in range. "
            f"Their mean distance outside five or six was {finals['mean_distance']:.3f} words.",
            "",
            f"With the trained estimates, mean squared error on the nine target predictions was **{direction}**. "
            "Both forecasts refer to the same chosen puzzles. This comparison tests the predictions. "
            "There was no second set of final boards to test the effect on puzzle choice.",
            "",
            *heading,
            *(_summary(r["date"], r) for r in finals["dates"]),
            _summary("All finals", finals),
            "",
            "## Each prediction and its outcome",
            "",
            "The creator gave each reader a probability of solving five or six. "
            "A score of five or six counts as one, any other score as zero. "
            "For each prediction, square the difference between its probability and that outcome. "
            "The tables above average those errors before rounding. A negative change favors learning.",
            "",
            "| News date | Reader | Solved | Tried | Initial chance | Trained chance | In range |",
            "| --- | --- | ---: | ---: | ---: | ---: | --- |",
            *(line for date in finals["dates"] for line in _detail(date)),
            "",
            "## The earlier dates",
            "",
            "These results were already available when the [plan](target_plan.md) was recorded. "
            "Training uses only previous updates. The follow-up uses all five. "
            "The table excludes the shared first day and every control play.",
            "",
            *heading,
            _summary("Training rounds 2–5", rows["training"]),
            _summary("Two follow-up dates", rows["audit"]),
            "",
            "A better forecast of an individual guess can coexist with a worse prediction of the final "
            "score. The creator assumes independent hits and tries the highest estimated chances first. "
            "The reader can use confirmed letters and choose a different order. Readers share each puzzle, "
            "and three dates provide little evidence about a new month or human players.",
            "",
            "In **Results → Evaluation** inspect any date and reader. The [data](target_forecast.json) include "
            "every probability pair. Run `python -B -m tools.target_forecast --check` to verify the saved reports "
            "and recount all 256 possible hit and miss patterns per forecast. It uses the [registered "
            "stopping rules](player.md) and starts no additional plays.",
            "",
        ]
    )


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--write", action="store_true")
    group.add_argument("--check", action="store_true")
    args = parser.parse_args(argv)
    with StudyLog("target_forecast", vars(args), enabled=__name__ == "__main__") as log:
        result = _published(Library())
        log.result = result
        content = markdown(result).encode()
        article = REPORT.with_suffix(".md")
        if args.write:
            delivery.write(REPORT, delivery.pretty(result))
            delivery.write(article, content)
        if (
            canonical(json.loads(REPORT.read_bytes())) != canonical(result)
            or article.read_bytes().replace(b"\r\n", b"\n") != content
        ):
            raise ValueError("Saved target forecasts differ from the checked plays")
        print("PASS", result["digest"])


if __name__ == "__main__":
    main()
