"""Two later dates, four sealed decisions and no further creator updates."""

from __future__ import annotations

import json
import re
from collections.abc import Sequence
from copy import deepcopy

from creator import policy
from news.edition import digest

from . import formal, proof, suite
from .edition import Edition
from .formal import _require, _same

_DAYS = 2
_CONSTRUCTION = ("budget", "layout_seed", "layout_limit", "max_nodes")
_PAIRED = {"control", "comparison"}


def _check_schedule(training_days, days):
    formal._check_days(training_days, formal._TRAIN_DAYS)
    formal._check_days(days, _DAYS)
    _require(days[0] > training_days[-1], "Both audit dates must follow training")


def _check_construction(manifests, training):
    # Both creators face the same daily options under the original search budget.
    originals = training["manifests"].values() if training is not None else ()
    first, *others = (*originals, *manifests.values())
    for manifest in others:
        for key in _CONSTRUCTION:
            _same(manifest[key], first[key], f"audit {key}")


def _check_pair(choice, control):
    # Even the first audit day starts with two different checkpoints.
    for key in ("manifest_digest", "pool_digest", "sample_digest"):
        _same(choice[key], control[key], f"control {key}")
    for key in ("layout_count", "combination_count", "signature_count"):
        _same(choice["selection"][key], control["selection"][key], f"control {key}")


def _compare(row, control):
    a, c = row["choice"], control["choice"]
    _check_pair(a, c)
    if a["id"] == c["id"]:
        _same(row["puzzle"]["words"], control["puzzle"]["words"], "identical choice sources")
        _same(row["puzzle"]["plays"], control["puzzle"]["plays"], "deterministic plays")
        _same(row["audits"], control["audits"], "deterministic audits")
    return policy.compare(a, row["puzzle"]["plays"], c, control["puzzle"]["plays"])


def _summary(rounds):
    pairs = suite._Pairs()
    readers = {who: suite._Reader() for who in formal._PEOPLE}
    for row in rounds:
        comparison = row["comparison"]
        pairs.add(comparison)
        exposure = {
            side: suite._exposure(item["choice"], item["puzzle"]["plays"])
            for side, item in (("adaptive", row), ("control", row["control"]))
        }
        # The shared reader summary excludes choices made before any updates.
        # Each audit choice follows five updates, including the first date.
        after = row["state_before"]["round"] + 1
        for who, group in readers.items():
            group.add(who, {"round": after, "exposure": exposure, **comparison})
    matched = pairs.report()
    a, c = matched["adaptive"], matched["control"]
    return {
        "pairs": len(rounds),
        "actual_plays": a["plays"] + c["plays"],
        "reused_plays": 0,
        "adaptive": a,
        "control": c,
        "matched": matched,
        "personas": {who: group.report() for who, group in readers.items()},
        "explanation": (
            f"On two later dates the trained creator averaged {a['mean_distance']:.3f} words "
            f"outside the 5–6 target, compared with {c['mean_distance']:.3f} for the initial creator. "
            f"The trained creator came closer on {matched['improved']} of 2 dates, "
            f"tied on {matched['tied']} and fell behind on {matched['regressed']}. "
            f"The creators chose different puzzles on {matched['changed']} of 2 dates. "
            "Neither learned during this comparison."
        ),
    }


def run(training: dict, editions: Sequence[Edition], *, on_event=None) -> dict:
    """Seal both pairs before the first attempt. Inherit every training setting."""
    formal._verify_training(training)
    settings = formal._settings(**training["settings"], on_event=on_event)
    days, manifests, ordered = formal._prepare(editions, _DAYS)
    training_days, parent = list(training["days"]), training["digest"]
    _check_schedule(training_days, days)
    _check_construction(manifests, training)
    frozen = deepcopy(training["frozen_state"])
    initial = policy.initial_state()
    seals = []
    for i, (day, edition) in enumerate(zip(days, ordered, strict=True), 1):
        ctx = formal._context("audit", i, day, f"audit-{i}")
        other = formal._context("control", i, day, f"audit-control-{i}")
        a = formal._seal(edition, manifests[day], frozen, settings, ctx, on_event)
        c = formal._seal(edition, manifests[day], initial, settings, other, on_event)
        _check_pair(a, c)
        seals.append(((ctx, a), (other, c)))

    def play(edition, seal):
        ctx, choice = seal
        # Edition.play reconstructs the selection from the sealed inputs before
        # opening a reader. Keep the original decision independent of that call.
        row = formal._play(edition, deepcopy(choice), ctx, settings, on_event)
        _same(row["choice"], choice, "precommitted audit choice")
        if settings["isolated"]:
            proof.wire_check(row["puzzle"])
        return row

    rounds = []
    for edition, (learned, baseline) in zip(ordered, seals, strict=True):
        row = play(edition, learned)
        formal._emit(on_event, learned[0], "completed", result=row)
        control = play(edition, baseline)
        comparison = _compare(row, control)
        formal._emit(on_event, baseline[0], "completed", result=control, comparison=comparison)
        rounds.append({**row, "control": control, "comparison": comparison})

    report = {
        "format": formal._FORMAT,
        "kind": "audit",
        "days": days,
        "manifests": manifests,
        "settings": settings,
        "training_days": training_days,
        "training_digest": parent,
        "rounds": rounds,
        "initial_state": deepcopy(frozen),
        "frozen_state": frozen,
        "summary": _summary(rounds),
    }
    report["digest"] = digest(report)
    verify(report, training)
    return report


def verify(report: dict, training: dict | None = None) -> bool:
    """Recompute the scores and checkpoint invariants. Use proof.verify_sources for replay."""
    try:
        formal._check_digest(report, "report")
        json.dumps(report, allow_nan=False)
        keys = formal._REPORT_FIELDS | {"training_days", "training_digest"}
        _require(set(report) == keys, "Unexpected audit report fields")
        _same(report["format"], formal._FORMAT, "report format")
        _same(report["kind"], "audit", "report kind")
        _require(re.fullmatch("[0-9a-f]{64}", report["training_digest"]), "Invalid training digest")
        days, manifests, rounds = report["days"], report["manifests"], report["rounds"]
        _check_schedule(report["training_days"], days)
        _require(set(manifests) == set(days), "Invalid manifest dates")
        _require(isinstance(rounds, list) and len(rounds) == _DAYS, "Expected two audit pairs")
        settings = report["settings"]
        _same(settings, formal._settings(**settings, on_event=None), "settings")
        frozen = report["frozen_state"]
        policy.rates(frozen)
        _same(frozen["round"], formal._TRAIN_DAYS, "fifth-round checkpoint")
        _same(report["initial_state"], frozen, "unchanged audit checkpoint")
        if training is not None:
            formal._verify_training(training)
            _same(report["training_digest"], training["digest"], "training digest")
            _same(report["training_days"], training["days"], "training dates")
            _same(settings, training["settings"], "training settings")
            _same(frozen, training["frozen_state"], "fifth update")
        _check_construction(manifests, training)
        for i, (day, row) in enumerate(zip(days, rounds, strict=True), 1):
            manifest = manifests[day]
            formal._check_digest(manifest, "manifest")
            _same(manifest["date"], day, "manifest date")
            _require(set(row) == formal._DAY_FIELDS | _PAIRED, "Unexpected audit round fields")
            base = {k: v for k, v in row.items() if k not in _PAIRED}
            formal._check_result(base, manifest, settings, frozen, i, f"audit-{i}")
            formal._check_result(
                row["control"], manifest, settings, policy.initial_state(), i, f"audit-control-{i}"
            )
            _same(row["comparison"], _compare(row, row["control"]), "paired comparison")
        _same(report["summary"], _summary(rounds), "audit summary")
    except (AttributeError, TypeError, KeyError, IndexError, OverflowError) as exc:
        raise ValueError("Malformed audit report") from exc
    return True
