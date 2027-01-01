"""Integrity and read-only publication of the two extra dates, outside the assignment split."""

from __future__ import annotations

import json
import re

from creator import policy
from news.acquire import canonical
from news.edition import digest
from solver.referee import PERSONAS

from . import delivery, studies
from .library import AUDIT, TRAINING, Library
from .transfer_counts import ARMS, DAYS, TRIALS, states, summarize

FREEZE = "transfer_freeze.json"
SCHEDULE = "transfer_choices.json"
REPORT = "transfer.json"


def signed(**body):
    return {**body, "digest": digest(body)}


def same(actual, expected, label):
    if canonical(actual) != canonical(expected):
        raise ValueError(f"Changed {label} in extra-date study")


def frozen(registration, training, timestamp):
    from tools import protocol

    protocol.check_collection(registration, timestamp)
    if training["kind"] != "training" or tuple(training["days"]) != TRAINING:
        raise ValueError("The published five learning puzzles are required")
    rates = {k: policy.rates(v) for k, v in states(training["frozen_state"]).items()}
    return signed(
        format=1,
        registered_at_ist=timestamp,
        registration=registration["digest"],
        training=training["digest"],
        engine=registration["engine"]["digest"],
        rates=rates,
        dates=list(DAYS),
        trials=TRIALS,
        settings={**registration["creator"]["search"], "budget": "full", "sample_size": None, "seed": 0},
    )


def plan(freeze, extra, decisions):
    """Bind the schedule to both complete editions and exactly one choice per setting."""
    from tools import protocol

    settings = {**extra.settings, "budget": "full", "sample_size": None, "seed": 0}
    same(settings, freeze["settings"], "search settings")
    if extra.code["digest"] != freeze["engine"] or extra.days != DAYS:
        raise ValueError("Missing or different extra-date inputs")
    protocol.check_editions(freeze, extra, DAYS)
    if len(decisions) != len(DAYS) * TRIALS:
        raise ValueError("Incomplete schedule of choices")
    for i, row in enumerate(decisions):
        day, offset = divmod(i, TRIALS)
        if set(row) != {"date", "offset", "picks", "layouts", "tier", "seal"}:
            raise ValueError("Unexpected selection fields")
        same(
            [row["date"], row["offset"], sorted(row["picks"])],
            [DAYS[day], offset, sorted(ARMS)],
            "date, offset or settings",
        )
        for value in (*row["picks"].values(), row["seal"]):
            if not isinstance(value, str) or not re.fullmatch("[a-f0-9]{64}", value):
                raise ValueError("Invalid choice or pool fingerprint")
        if (
            type(row["layouts"]) is not int
            or row["layouts"] < 1
            or row["tier"] not in ("standard", "fallback", "reuse")
        ):
            raise ValueError("Invalid layout count or search outcome")
    return signed(
        freeze=freeze["digest"],
        identity=extra.identity(DAYS),
        decisions=decisions,
    )


def report(freeze, schedule, rows):
    summary = summarize(rows, days=DAYS, trials=TRIALS)
    for decision, row in zip(schedule["decisions"], rows, strict=True):
        same(row["picks"], decision["picks"], "played choices")
    searches = schedule["decisions"]
    return signed(
        freeze=freeze["digest"],
        schedule=schedule["digest"],
        identity=schedule["identity"],
        rates=freeze["rates"],
        readers=list(PERSONAS),
        summary=summary,
        searches={
            "layouts": sum(d["layouts"] for d in searches),
            "fallback": sum(d["tier"] == "fallback" for d in searches),
            "reuse": sum(d["tier"] == "reuse" for d in searches),
        },
        rows=rows,
    )


def publication(library):
    """Read only named files and a fixed pair of dates. Keep the main run library unchanged."""
    if not {*TRAINING, *AUDIT} <= set(library.days):
        return None
    if not studies._path(library, "docs", "build", REPORT).is_file():
        return None
    registration = _registration(library)
    training = delivery._reference(library, "training")
    if training["digest"] != digest({k: v for k, v in training.items() if k != "digest"}):
        raise ValueError("Invalid training report")
    freeze = studies._read(library, FREEZE)
    same(freeze, frozen(registration, training, freeze["registered_at_ist"]), "training evidence")
    for day in DAYS:
        for kind in ("news", "syntax", "banks"):
            studies._path(library, library.data.name, kind, day + ".json.gz")
    extra = Library(library.data, allowed_days=DAYS)
    schedule = studies._read(library, SCHEDULE)
    same(schedule, plan(freeze, extra, schedule["decisions"]), "selection schedule")
    saved = studies._read(library, REPORT)
    same(saved, report(freeze, schedule, saved["rows"]), "score table")
    return extra, saved


def _registration(library):
    record = json.loads(studies._path(library, "docs", "experiment.json").read_bytes())
    same(record, signed(**{k: v for k, v in record.items() if k != "digest"}), "protocol digest")
    if record["frozen"] is not True or record["engine"] != library.code:
        raise ValueError("Different registration")
    return record


def catalogue(main, extra):
    """Expose credited stories and clue banks without adding eligible practice or training dates."""
    if extra is None:
        return main
    found = extra.list()
    if {row["date"] for row in main["editions"]}.intersection(DAYS):
        raise ValueError("Overlapping library dates")
    return {
        **main,
        "editions": sorted(main["editions"] + found["editions"], key=lambda item: item["date"]),
        "totals": {k: v + found["totals"][k] for k, v in main["totals"].items()},
        **{k: main[k] + found[k] for k in ("answers", "variants")},
    }
