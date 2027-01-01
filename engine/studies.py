"""Optional practice evidence for Results. Never open a journal or replay a study here."""

from __future__ import annotations

import json
import math
import zlib

from news.acquire import canonical
from news.edition import digest

from . import jobs
from .library import BUDGETS, DEVELOPMENT

INDEX = "study_index.json"
REVISIONS = ("baseline", "revised", "registered")
REPORTS = (
    *(f"scale_{r}" for r in REVISIONS),
    "ten_day",
    "breakdown",
    "reading_counts",
    "variant_counts",
)
ATTACHED = {"rate_study": "rates", "order_study": "orders", "sequence_study": "sequence"}
_LIMIT = 2 * 1024 * 1024
INVALID = (
    LookupError,
    ValueError,
    TypeError,
    AttributeError,
    ArithmeticError,
    RuntimeError,
    OSError,
    EOFError,
    zlib.error,
)


def _path(library, *parts):
    path = library.data.parent.resolve().joinpath(*parts)
    if path.resolve() != path:
        raise ValueError("A public study file cannot redirect to another path")
    return path


def _number(text):
    value = float(text)
    if not math.isfinite(value):
        raise ValueError("Nonfinite value in study")
    return value


def _read(library, name):
    path = _path(library, "docs", "build", name)
    with path.open("rb") as source:
        data = source.read(_LIMIT + 1)
    if len(data) > _LIMIT:
        raise ValueError(f"Oversized study file {name}")
    return json.loads(data, parse_float=_number, parse_constant=_number)


def _reports(library):
    # The index can never supply a path, an extra report or an alternate date.
    reports = {name: _read(library, name + ".json") for name in REPORTS}
    for name in ATTACHED:
        if _path(library, "docs", "build", name + ".json").is_file():
            reports[name] = _read(library, name + ".json")
    return reports


def _index(library, reports):
    from tools import scale_report as scale

    current = reports["scale_registered"]
    identity = library.identity(DEVELOPMENT)
    if (
        current["revision"] != "registered"
        or not current["engine"] == library.code["digest"] == scale.REGISTERED
        or not current["reader"] == library.code["files"]["solver/reader.py"] == scale.READER
        or not current["search"] == library.settings == scale.SEARCH
        or current["identity"] != identity
        or set(current["runs"]) != set(BUDGETS)
    ):
        raise ValueError("The practice inputs or registered engine changed")
    _path(library, library.data.name, "results", "index.json")
    refs = jobs.references(library)
    runs = {}
    for budget in BUDGETS:
        run = current["runs"][budget]
        key = "ref-" + scale._key(budget)
        ref = refs[key]
        if (
            run["id"] != key
            or canonical(run["config"]) != canonical(scale._schedule(budget))
            or ref["days"] != list(DEVELOPMENT)
            or ref["identity"] != identity
            or ref["digest"] != run["bundle_digest"]
            or not _path(library, library.data.name, "results", key + ".json.gz").is_file()
        ):
            raise ValueError(f"Changed practice reference {key}")
        runs[key] = ref["digest"]
    for name in ATTACHED:
        if name not in reports:
            continue
        attached = reports[name]
        if (
            canonical(attached["source"]) != canonical(reports["breakdown"]["source"])
            or digest({k: v for k, v in attached.items() if k != "digest"}) != attached["digest"]
        ):
            raise ValueError(f"Invalid {name} report or mismatched full-reading archive")
    body = {
        "format": 1,
        "engine": current["engine"],
        "reader": current["reader"],
        "identity": identity,
        "dates": list(DEVELOPMENT),
        "runs": runs,
        "reports": {name + ".json": digest(value) for name, value in reports.items()},
    }
    return {**body, "digest": digest(body)}


def _match(row, run, identity):
    expected = {
        "kind": "suite",
        "identity": identity,
        "total": run["pairs"],
        "articles": run["coverage"]["articles"],
        **{key: run[key] for key in ("id", "config", "plays", "attempts", "summary")},
    }
    if canonical({key: row[key] for key in expected}) != canonical(expected):
        raise ValueError(f"Practice results differ for {run['id']}")


def _summary(run):
    summary = run["summary"]
    matched = summary["matched"]
    return {
        "pairs": run["pairs"],
        "plays": run["plays"],
        "attempts": run["attempts"],
        "articles": run["coverage"]["articles"],
        "puzzles": summary["unique_puzzles"]["combined"],
        "sets": summary["unique_answer_sets"],
        "learning": matched["adaptive"]["mean_distance"],
        "fixed": matched["control"]["mean_distance"],
        "joint_learning": matched["adaptive"]["all_in_band_rate"],
        "joint_fixed": matched["control"]["all_in_band_rate"],
    }


def _view(index, reports):
    def example(name, key):
        report = reports[name]
        return {"totals": report["totals"], "example": report["examples"][key]}

    return {
        "digest": index["digest"],
        "revisions": {
            r: {b: _summary(reports["scale_" + r]["runs"][b]) for b in BUDGETS} for r in REVISIONS
        },
        "ten": {
            k: v
            for k, v in reports["ten_day"].items()
            if k not in {"trial_hashes_by_offset", "search_exceptions"}
        },
        "breakdown": reports["breakdown"],
        **{key: reports[name] for name, key in ATTACHED.items() if name in reports},
        "variants": example("variant_counts", "headline_gain"),
        "reading": example("reading_counts", "gained"),
    }


def load(library, experiments):
    """Bind the checksummed reports to the already verified public experiment rows."""
    try:
        index = _read(library, INDEX)
        reports = _reports(library)
        if canonical(index) != canonical(_index(library, reports)):
            return None
        for run in reports["scale_registered"]["runs"].values():
            (row,) = (item for item in experiments if item["id"] == run["id"])
            _match(row, run, index["identity"])
        return _view(index, reports)
    except INVALID:
        # A partial release, damaged file or stale reference cannot hide other results.
        return None
