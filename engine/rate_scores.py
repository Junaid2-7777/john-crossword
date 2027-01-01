"""Read only verified score triples for an exact registered practice decision."""

from __future__ import annotations

import gzip
import hashlib
import json
import re
from functools import lru_cache

from creator import policy
from news.edition import digest
from solver.referee import PERSONAS

from . import jobs, studies

RUN = "ref-practice-full-10000"
REPORT = "rate_study.json"
TABLE = "rate_scores.jsonl.gz"
MASKS = 1 << len(policy.CELLS)
_LIMIT = 40 * 1024 * 1024


def mapping(ids):
    """Number identical boards once, in order of first use across switches."""
    if len(ids) != MASKS:
        raise ValueError("Incomplete settings in score comparison")
    seen = {}
    return [seen.setdefault(key, len(seen)) for key in ids]


def seal(header_digest, ids):
    return digest([header_digest, ids])


def endpoints(header, row):
    """Match the actual players, attempts and choices in the full-reading reference."""
    from tools.rate_statistics import validate

    position, fingerprint, groups, outcomes = row
    if (
        type(position) is not int
        or header["position"] != position
        or header["round"] == 1
        or not re.fullmatch("[0-9a-f]{64}", fingerprint)
    ):
        raise ValueError("Unexpected position or missing choice fingerprint")
    validate(header["date"], groups, outcomes)
    fixed, learned = outcomes[groups[0]], outcomes[groups[-1]]
    changed = groups[0] != groups[-1]
    if (
        learned[:3] != [header["scores"][p] for p in PERSONAS]
        or fixed[:3] != [header["control_scores"][p] for p in PERSONAS]
        or changed != header["changed"]
        or header["plays"] != (6 if changed else 3)
        or header["attempts"] != learned[3] + (fixed[3] if changed else 0)
        or header["skipped"] != 24 - learned[3]
        or header["gave_up"] != learned[4]
        or header["early_stops"] != learned[5]
    ):
        raise ValueError("Learning or fixed scores differ from the original practice decision")


def table_path(library):
    return studies._path(library, "docs", "build", TABLE)


@lru_cache(maxsize=1)
def _lines(path, marker, expected):
    # Cache immutable bytes, never a caller's parsed result. Any write changes the marker.
    with gzip.open(path, "rb") as source:
        raw = source.read(_LIMIT + 1)
    if len(raw) > _LIMIT or hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError("Different score archive")
    return raw.splitlines()


def table(library, report):
    path = table_path(library)
    st = path.stat()
    lines = _lines(path, (st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns), report["table_digest"])
    if len(lines) != report["overall"]["decisions"]:
        raise ValueError("Missing decisions in score archive")
    return lines


def lookup(library, run, header, picks):
    """A stale or absent study leaves the original forecast-only view intact."""
    if run["id"] != RUN or run.get("source") != "reference" or header["round"] == 1:
        return None
    try:
        index = studies._read(library, studies.INDEX)
        if index.pop("digest") != digest(index):
            return None
        report = studies._read(library, REPORT)
        source = report["source"]
        if (
            digest(report) != index["reports"][REPORT]
            or source["run"] != RUN
            or source["identity"] != run["identity"]
            or source["engine"] != library.code["digest"]
            or source["config"] != run["config"]
            or source["bundle_digest"] != index["runs"][RUN]
            or source["bundle_digest"] != jobs.references(library)[RUN]["digest"]
            or report["cells"] != list(policy.CELLS)
            or report["reader_order"] != list(PERSONAS)
        ):
            return None
        i = (header["trial"] - 1) * 4 + header["round"] - 2
        row = json.loads(table(library, report)[i])
        endpoints(header, row)
        ids = [pick["id"] for pick in picks]
        _, fingerprint, groups, outcomes = row
        if fingerprint != seal(header["digest"], ids) or groups != mapping(ids):
            return None
        return {
            "boards": len(outcomes),
            "attempts": sum(outcome[3] for outcome in outcomes),
            "scores": [dict(zip(PERSONAS, outcomes[group][:3], strict=True)) for group in groups],
            "digest": fingerprint,
        }
    except studies.INVALID:
        return None
