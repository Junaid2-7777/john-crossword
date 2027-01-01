"""Hold out a date while varying the number and order of earlier practice updates."""

from __future__ import annotations

import argparse
import gzip
import io
import json
from hashlib import sha256
from pathlib import Path
from time import monotonic

from creator import policy
from engine import delivery, jobs, local, rate_scores, studies
from engine.library import DEVELOPMENT, ROOT, Library
from news.acquire import canonical
from news.edition import digest
from solver.referee import PERSONAS
from tools import learning_breakdown, sequence_counts, sequence_table
from tools.benchmark_study import StudyLog

_LIMIT = 16 * 1024 * 1024
_SETTINGS = {"selection_seed": 0, "layout_seed": 0, "budget": "full", "sample_size": None}


def _token(source, days, updates):
    paths = (__file__, sequence_counts.__file__, sequence_table.__file__)
    code = [sha256(Path(p).read_bytes().replace(b"\r\n", b"\n")).hexdigest() for p in paths]
    return digest([source, days, updates, _SETTINGS, code])


def _prefix(ledger, token, total):
    """A resumed writer must use every previously saved position exactly once."""
    rows = []
    done = plays = attempts = 0

    def visit(event):
        nonlocal done, plays, attempts
        data = event["data"]
        if (
            event["event"] != "study-progress"
            or data.get("tool") != "sequence_study"
            or data.get("mode") != "write"
            or data.get("token") != token
        ):
            return
        (row,) = data["rows"]
        sequence_table.validate_row(row)
        count = len(row[2])
        plays += len(row[3]) * len(PERSONAS)
        attempts += sum(sum(b["attempts"]) for b in row[3])
        if (
            not row[1] == done == data["done"] - count
            or not data["done"] <= data["total"] == total
            or plays != data["actual_plays"]
            or attempts != data["actual_attempts"]
        ):
            raise ValueError("Invalid or interrupted sequence-study prefix")
        rows.append(row)
        done += count

    ledger.check(visit)
    return rows


def _read(path):
    with gzip.open(path, "rb") as stream:
        raw = stream.read(_LIMIT + 1)
    if len(raw) > _LIMIT or not raw.endswith(b"\n"):
        raise ValueError("Invalid sequence table size or incomplete last row")
    return raw


def _compute(library, source, log, *, write, replay, days=DEVELOPMENT, updates=5, progress=print):
    """Play new dated choices, or only recount previously logged inputs."""
    table = sequence_table.Table(days, updates)
    archived = None
    if write:
        token = _token(source, days, updates)
        saved = _prefix(log.ledger, token, table.total)
        if saved:
            progress(f"Resuming after {len(saved)} completed batches")
    elif replay:
        saved = []
    else:
        archived = _read(studies._path(library, "docs", "build", sequence_table.TABLE))
        saved = [json.loads(line) for line in archived.splitlines()]
    editions = {}
    start = monotonic()
    raw = io.BytesIO()
    batches = 0
    for depth, part in sequence_table.chunks(len(days), updates):
        if batches < len(saved):
            row = table.extend(depth, part, saved=saved[batches])
        else:
            if archived is not None:
                raise ValueError("Sequence table ends before the last held-out date")
            if not editions:
                editions = {day: library.edition(day, "full") for day in days}
            row = table.extend(depth, part, editions=editions)
            numbers = (table.done, table.total, table.plays, table.attempts)
            if write:
                log.sequence_batch(token, *numbers, row)
            else:
                log.progress(*numbers)
            if batches % 10 == 0 or table.done == table.total:
                progress(
                    f"{table.done:,}/{table.total:,} prefix positions, "
                    f"{len(table.boards):,} distinct puzzles, {monotonic() - start:.1f} s"
                )
        raw.write(canonical(row) + b"\n")
        batches += 1
    data = raw.getvalue()
    if (
        len(saved) > batches
        or table.done != table.total
        or len(data) > _LIMIT
        or (archived is not None and data != archived)
    ):
        raise ValueError("Mismatched sequence table length or encoding")
    stats = sequence_counts.summarize(days, table.layers, table.boards)
    if stats["prefix_positions"] != table.total:
        raise ValueError("Schedule counts do not cover the entire saved table")
    report = {
        "source": source,
        "reader_order": list(PERSONAS),
        "cells": list(policy.CELLS),
        "settings": {**library.settings, **_SETTINGS, "initial_state": policy.initial_state()},
        "distinct_boards": len(table.boards),
        "actual_plays": table.plays,
        "actual_attempts": table.attempts,
        "table_digest": sha256(data).hexdigest(),
        **stats,
    }
    return {**report, "digest": digest(report)}, data


def verify_table(library, source, report):
    """Recount all schedules and their paired changes without executing a player."""
    result, _ = _compute(library, source, None, write=False, replay=False)
    if canonical(result) != canonical(report):
        raise ValueError("Sequence study differs from the counterbalanced schedules")


def _execute(args, log):
    library = Library(allowed_days=DEVELOPMENT)
    package = jobs.read_bundle(library, rate_scores.RUN)
    source = learning_breakdown._source(studies._read(library, "scale_registered.json"), package)
    if library.identity(DEVELOPMENT) != source["identity"]:
        raise ValueError("Practice source and registered archive differ")
    if args.write or args.replay:
        library.verify_inputs(DEVELOPMENT, rebuild=True)
    report, data = _compute(
        library,
        source,
        log,
        write=args.write,
        replay=args.replay,
        progress=lambda s: print(s, flush=True),
    )
    log.result = report
    if (
        report["schedules"] != 151_200
        or report["scored_positions"] != 907_200
        or report["prefix_positions"] != 187_300
        or report["order_effect"]["groups"] != 1260
        or report["order_effect"]["orders_per_group"] != 120
        or Library(allowed_days=DEVELOPMENT).identity(DEVELOPMENT) != source["identity"]
    ):
        raise ValueError("Unexpected sequence counts or changed practice files")
    archive = studies._path(library, "docs", "build", sequence_table.TABLE)
    result = studies._path(library, "docs", "build", sequence_table.REPORT)
    article = studies._path(library, "docs", "build", "sequence_study.md")
    body = sequence_counts.markdown(report).encode()
    if args.write:
        if not archive.exists():
            delivery.write(archive, gzip.compress(data, compresslevel=6, mtime=0))
        elif _read(archive) != data:
            raise ValueError("Refusing to overwrite a different sequence table")
        delivery.write(result, delivery.pretty(report))
        delivery.write(article, body)
    if (
        canonical(studies._read(library, sequence_table.REPORT)) != canonical(report)
        or article.read_bytes().replace(b"\r\n", b"\n") != body
        or _read(archive) != data
    ):
        raise ValueError("The sequence study differs from the published files")
    print("PASS", report["digest"])


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--write", action="store_true", help="Measure all held-out practice schedules")
    mode.add_argument("--check", action="store_true", help="Recount from the published decisions")
    parser.add_argument("--replay", action="store_true", help="Rebuild the decisions and plays as well")
    args = parser.parse_args(argv)
    if args.replay and not args.check:
        parser.error("--replay requires --check")
    with (
        local.owner(ROOT / ".work" / "sequence-study"),
        StudyLog("sequence_study", vars(args), enabled=True) as log,
    ):
        _execute(args, log)


if __name__ == "__main__":
    main()
