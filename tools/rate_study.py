"""Measure all 32 rate settings on the recorded full-reading practice decisions."""

from __future__ import annotations

import argparse
import gzip
import hashlib
import io
import json
from collections import Counter
from itertools import islice
from pathlib import Path
from time import monotonic

from creator import policy
from engine import decision, delivery, history, jobs, local, rate_scores, studies, suite
from engine.library import DEVELOPMENT, ROOT, Library
from news.acquire import canonical
from news.edition import digest
from solver.referee import PERSONAS
from tools import learning_breakdown as breakdown
from tools.benchmark_study import StudyLog
from tools.rate_statistics import Totals

# Each trial contains four decisions after the first observation.
_PERIOD = 10
_FILE = "rate_study.md"


def _outcome(choice, plays):
    values = policy.metrics(choice, plays)
    return [
        *(values["solved"][p] for p in PERSONAS),
        values["attempts"],
        values["gave_up"],
        values["early_stops"],
    ]


def _observe(edition, group_choices, pair, header):
    """Use the original endpoint plays. Execute each new board only once per decision."""
    if canonical(group_choices[0]) != canonical(pair["control"]["choice"]) or canonical(
        group_choices[-1]
    ) != canonical(pair["choice"]):
        raise ValueError("Rate settings must reconstruct both original choices")
    ids = [c["id"] for c in group_choices]
    groups = rate_scores.mapping(ids)
    endpoints = {
        ids[0]: pair["control"]["puzzle"]["plays"],
        ids[-1]: pair["puzzle"]["plays"],
    }
    outcomes = []
    for group, choice in zip(groups, group_choices, strict=True):
        if group < len(outcomes):
            continue
        plays = endpoints.get(choice["id"])
        if plays is None:
            plays = edition.play(
                choice, puzzle_id=f"practice-rates-{header['position']}-{group}", isolated=False
            )["puzzle"]["plays"]
        outcomes.append(_outcome(choice, plays))
    return [header["position"], rate_scores.seal(header["digest"], ids), groups, outcomes]


def _trial(editions, trial, headers, config):
    n = len(config["blocks"])
    block = trial % n
    offset = suite.search_offset(trial, n, config["refresh"])
    state, rows = policy.initial_state(), []
    seed, size = config["seed"], config["sample_size"]
    for step, (edition, header) in enumerate(zip(editions, headers, strict=True), 1):
        # Make every selection before replaying either original endpoint for this day.
        choices = None
        if step > 1:
            choices = decision.switches(
                edition, state, seed=suite._selection_seed(seed, trial, step), sample_size=size
            )
        pair = suite._pair(
            edition,
            edition.manifest,
            state,
            trial=trial,
            block_index=block,
            round_number=step,
            seed=seed,
            sample_size=size,
            isolated=False,
            detailed=True,
            offset=offset,
        )
        if history.header(pair["record"]) != header:
            raise ValueError("The full-reading practice record did not reproduce exactly")
        if choices is not None:
            rows.append(_observe(edition, choices, pair, header))
        # No alternative observation can affect tomorrow's count pairs.
        state = pair["state_after"]
    return rows


def _token(source):
    """Only the same code and identical registered archive may resume this experiment."""
    files = (Path(__file__), Path(decision.__file__), Path(rate_scores.__file__))
    hashes = [hashlib.sha256(p.read_bytes().replace(b"\r\n", b"\n")).hexdigest() for p in files]
    return digest([source, hashes])


def _resume(ledger, token, trials):
    """The synced JSON log is also the recovery record. Never trust an unrelated invocation."""
    saved = []
    if ledger is None:
        return saved

    def visit(event):
        data = event["data"]
        if (
            event["event"] != "study-progress"
            or data.get("tool") != "rate_study"
            or data.get("mode") != "write"
            or data.get("token") != token
        ):
            return
        rows, end = data["rows"], data["done"]
        if (
            data["total"] != trials
            or type(end) is not int
            or not 0 < end <= trials
            or not rows
            or len(rows) % 4
            or end * 4 - len(rows) != len(saved)
        ):
            raise ValueError("Nonconsecutive rate checkpoints")
        saved.extend(canonical(row) for row in rows)

    ledger.check(visit)
    return saved


def _frames(package):
    it = iter(history.reference_headers(package))
    while chunk := list(islice(it, suite.ROUNDS)):
        if len(chunk) != suite.ROUNDS:
            raise ValueError("Missing rounds in the registered archive")
        yield chunk


def _books(library, config, trial, cache):
    blocks = config["blocks"]
    index = trial % len(blocks)
    offset = suite.search_offset(trial, len(blocks), config["refresh"])
    if index not in cache or cache[index][0] != offset:
        books = [library.edition(day, budget="full").for_search(offset) for day in blocks[index]]
        cache[index] = (offset, books)
    return cache[index][1]


def _compute(library, source, package, log, *, measure, resume, progress=print):
    """Recount all rows. During measurement, replay any trial absent from this log."""
    config = source["config"]
    trials = config["trials"]
    if resume and not measure:
        raise ValueError("A recount cannot resume measurements")
    token = _token(source)
    if measure:
        saved = _resume(log.ledger, token, trials) if resume else []
    else:
        published = studies._read(library, rate_scores.REPORT)
        saved = rate_scores.table(library, published)
        if len(saved) != trials * 4:
            raise ValueError("Wrong decision count in the score table")
    if len(saved) % 4 or len(saved) > trials * 4:
        raise ValueError("Unexpected checkpoint length")
    if measure and saved:
        progress(f"Resuming after {len(saved) // 4:,} trials verified from benchmarks.json")
    counts = Counter(replayed_plays=0, replayed_attempts=0, added_plays=0, added_attempts=0)
    stats = Totals()
    first_alternative = None
    cache, batch, output = {}, [], io.BytesIO()
    started = monotonic()
    for trial, headers in zip(range(trials), _frames(package), strict=True):
        offset = trial * 4
        if offset < len(saved):
            rows = [json.loads(line) for line in saved[offset : offset + 4]]
        else:
            rows = _trial(_books(library, config, trial, cache), trial, headers, config)
            if resume:
                batch.extend(rows)
        for header in headers:
            counts["replayed_plays"] += header["plays"]
            counts["replayed_attempts"] += header["attempts"]
        for header, row in zip(headers[1:], rows, strict=True):
            rate_scores.endpoints(header, row)
            _, _, groups, outcomes = row
            if first_alternative is None and len(outcomes) >= 3:
                first_alternative = header["position"]
            stats.add(header["date"], groups, outcomes)
            counts["added_plays"] += len(outcomes) * len(PERSONAS) - header["plays"]
            counts["added_attempts"] += sum(o[3] for o in outcomes) - header["attempts"]
            output.write(canonical(row) + b"\n")
        done = trial + 1
        if measure and offset >= len(saved) and (done == 1 or done % _PERIOD == 0 or done == trials):
            plays = counts["replayed_plays"] + counts["added_plays"]
            attempts = counts["replayed_attempts"] + counts["added_attempts"]
            if resume:
                log.rate_batch(token, done, trials, plays, attempts, batch)
                batch = []
            else:
                log.progress(done, trials, plays, attempts)
            if done == 1 or done % 50 == 0 or done == trials:
                progress(
                    f"{done:,}/{trials:,} trials  {counts['added_plays']:,} extra plays  "
                    f"{attempts:,} total attempts  {monotonic() - started:.1f}s"
                )
    if batch or min(counts.values()) < 0:
        raise ValueError("Missing results in the rate comparison")
    raw = output.getvalue()
    report = {
        "source": source,
        "cells": list(policy.CELLS),
        "reader_order": list(PERSONAS),
        "trials": trials,
        "first_alternative": first_alternative,
        **counts,
        "actual_plays": counts["replayed_plays"] + counts["added_plays"],
        "actual_attempts": counts["replayed_attempts"] + counts["added_attempts"],
        "table_digest": hashlib.sha256(raw).hexdigest(),
        **stats.summary(),
    }
    return {**report, "digest": digest(report)}, raw


def verify_table(library, source, package, report):
    """Rebuild every count and endpoint against the archive without executing any players."""
    expected, _ = _compute(library, source, package, None, measure=False, resume=False)
    if canonical(expected) != canonical(report):
        raise ValueError("Rate study differs from the score table or registered full-reading run")


def _write_table(library, raw):
    path = rate_scores.table_path(library)
    if path.exists():
        with gzip.open(path, "rb") as f:
            if f.read(len(raw) + 1) != raw:
                raise ValueError("Refusing to overwrite a different score table")
        return
    with io.BytesIO() as out:
        with gzip.GzipFile(fileobj=out, mode="wb", compresslevel=6, mtime=0) as f:
            f.write(raw)
        delivery.write(path, out.getvalue())


def _execute(args, log):
    from tools.rate_report import markdown

    library = Library(allowed_days=DEVELOPMENT)
    current = studies._read(library, "scale_registered.json")
    package = jobs.read_bundle(library, rate_scores.RUN)
    source = breakdown._source(current, package)
    if library.identity(DEVELOPMENT) != source["identity"]:
        raise ValueError("Required the registered full-reading development inputs")
    measure = args.write or args.replay
    if measure:
        library.verify_inputs(DEVELOPMENT, rebuild=True)
    report, raw = _compute(
        library,
        source,
        package,
        log,
        measure=measure,
        resume=args.write,
        progress=lambda text: print(text, flush=True),
    )
    log.result = report
    if Library(allowed_days=DEVELOPMENT).identity(DEVELOPMENT) != source["identity"]:
        raise ValueError("The development inputs changed during measurement")
    story = markdown(report).encode()
    doc = studies._path(library, "docs", "build", _FILE)
    path = studies._path(library, "docs", "build", rate_scores.REPORT)
    if args.write:
        _write_table(library, raw)
        delivery.write(path, delivery.pretty(report))
        delivery.write(doc, story)
    if (
        canonical(studies._read(library, rate_scores.REPORT)) != canonical(report)
        or doc.read_bytes().replace(b"\r\n", b"\n") != story
        or (measure and b"\n".join(rate_scores.table(library, report)) + b"\n" != raw)
    ):
        raise ValueError("Rate measurements differ from the published files")
    print("PASS", report["digest"])


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check", action="store_true", help="recount all 32 settings against the archive")
    mode.add_argument("--write", action="store_true", help="play and save, resuming a recorded prefix")
    parser.add_argument(
        "--replay", action="store_true", help="with --check, independently replay every board"
    )
    args = parser.parse_args(argv)
    if args.replay and not args.check:
        parser.error("--replay requires --check")
    with (
        local.owner(ROOT / ".work" / "rate-study"),
        StudyLog("rate_study", vars(args), enabled=__name__ == "__main__") as log,
    ):
        _execute(args, log)


if __name__ == "__main__":
    main()
