"""Compare four frozen summaries of five training puzzles on two extra news dates."""

from __future__ import annotations

import argparse
from pathlib import Path

from engine import delivery, local, studies, transfer
from engine.library import DATA, ROOT, Library
from engine.transfer_counts import ARMS, DAYS, TRIALS, states, validate_row
from news import acquire
from news.edition import digest
from solver.referee import PERSONAS
from tools import protocol
from tools.benchmark_study import StudyLog

DOCS = ROOT / "docs" / "build"


def _freeze(registration, training, *, create):
    path = DOCS / transfer.FREEZE
    if create and not path.exists():
        for day in DAYS:
            if (acquire.CACHE / day).exists() or any(
                (DATA / k / (day + ".json.gz")).exists() for k in ("news", "syntax", "banks")
            ):
                raise ValueError(f"Found {day} before recording the comparison settings")
        record = transfer.frozen(registration, training, acquire.stamp())
        delivery.write(path, delivery.pretty(record))
    record = transfer.signed(**protocol._read_record(path))
    transfer.same(record, transfer.frozen(registration, training, record["registered_at_ist"]), "rates")
    return record


def _selection(base, day, offset, variants):
    extra = base.for_search(offset)
    manifest = extra.manifest
    choices = {arm: extra.select(variants[arm], seed=0, sample_size=None) for arm in ARMS}
    if manifest["date"] != day or manifest["layout_seed"] != offset or manifest["budget"] != "full":
        raise ValueError("Different date, offset or reading budget")
    for arm, item in choices.items():
        selection = item["selection"]
        if (
            item["manifest_digest"] != manifest["digest"]
            or item["pool_digest"] != manifest["pool_digest"]
            or item["sample_digest"] != choices["fixed"]["sample_digest"]
            or selection["state"] != variants[arm]
            or selection["sample_size"] is not None
            or selection["seed"] != 0
            or selection["layout_count"] != manifest["pool"]["layout_count"]
            or selection["combination_count"] != manifest["pool"]["combination_count"]
        ):
            raise ValueError("All four decisions require the same complete layout sample")
    decision = {
        "date": day,
        "offset": offset,
        "picks": {arm: c["id"] for arm, c in choices.items()},
        "layouts": manifest["pool"]["layout_count"],
        "tier": "reuse"
        if manifest.get("reuse")
        else "fallback"
        if manifest.get("fallback")
        else "standard",
        "seal": digest([manifest["digest"], choices]),
    }
    return decision, extra, choices


def _schedule(books, freeze, variants, log):
    rows = []
    for day in DAYS:
        base = books.edition(day)
        for offset in range(TRIALS):
            decision, _, _ = _selection(base, day, offset, variants)
            rows.append(decision)
            if len(rows) % 32 == 0:
                log.progress(len(rows), TRIALS * len(DAYS), 0, 0)
                print(f"{len(rows)}/{TRIALS * len(DAYS)} selected, no plays", flush=True)
    return transfer.plan(freeze, books, rows)


def _play(base, decision, variants):
    day, offset = decision["date"], decision["offset"]
    replay, extra, choices = _selection(base, day, offset, variants)
    transfer.same(replay, decision, "committed decision")
    boards = {}
    for arm, choice in choices.items():
        key = choice["id"]
        if key in boards:
            continue
        label = f"transfer-{day}-{offset}-{arm}"
        record = extra.play(choice, puzzle_id=label, isolated=False)
        metrics = record["metrics"]
        boards[key] = {
            "scores": [metrics["solved"][who] for who in PERSONAS],
            "attempts": metrics["attempts"],
            "gave_up": metrics["gave_up"],
            "early": metrics["early_stops"],
            "trace": digest(record),
        }
    return {"date": day, "offset": offset, "picks": replay["picks"], "boards": boards}


def _token(schedule):
    from engine import transfer_counts

    paths = [Path(m.__file__) for m in (transfer, transfer_counts)] + [Path(__file__)]
    return digest([schedule["digest"], [protocol._file_hash(path) for path in paths]])


def _cost(row):
    return len(row["boards"]) * len(PERSONAS), sum(b["attempts"] for b in row["boards"].values())


def _resume(ledger, schedule, token):
    """Reuse only exact, consecutive measurements tied to this schedule and implementation."""
    saved = []
    if ledger is None:
        return saved
    plays = attempts = 0

    def visit(event):
        nonlocal plays, attempts
        data = event["data"]
        if (
            event["event"] != "study-progress"
            or data.get("tool") != "transfer_study"
            or data.get("mode") != "write"
            or data.get("token") != token
        ):
            return
        if len(saved) >= len(schedule["decisions"]):
            raise ValueError("Surplus transfer checkpoint")
        entry = schedule["decisions"][len(saved)]
        row = data["row"]
        validate_row(row, entry["date"], entry["offset"])
        transfer.same(row["picks"], entry["picks"], "resumed choices")
        n, m = _cost(row)
        plays += n
        attempts += m
        transfer.same(
            [data[k] for k in ("total", "done", "actual_plays", "actual_attempts")],
            [len(schedule["decisions"]), len(saved) + 1, plays, attempts],
            "resumed totals",
        )
        saved.append(row)

    ledger.check(visit)
    return saved


def _measure(books, variants, schedule, log, *, check):
    token = _token(schedule)
    rows = [] if check else _resume(log.ledger, schedule, token)
    plays = sum(_cost(r)[0] for r in rows)
    attempts = sum(_cost(r)[1] for r in rows)
    todo = schedule["decisions"]
    if rows:
        print(f"Recovered {len(rows)} complete matches", flush=True)
    for entry in todo[len(rows) :]:
        row = _play(books.edition(entry["date"]), entry, variants)
        validate_row(row, entry["date"], entry["offset"])
        n, m = _cost(row)
        plays += n
        attempts += m
        rows.append(row)
        if not check:
            log.transfer_row(token, len(rows), plays, attempts, row)
        if len(rows) == 1 or len(rows) % 32 == 0:
            if check:
                log.progress(len(rows), len(todo), plays, attempts)
            print(f"{len(rows)}/{len(todo)} matches, {plays} plays, {attempts} guesses", flush=True)
    return rows


def _run(args):
    registration = protocol.verify()
    training = protocol.prerequisites(registration, audit=True)
    variants = states(training["frozen_state"])
    freeze = _freeze(registration, training, create=args.freeze)
    print("Frozen comparisons", freeze["digest"], flush=True)
    if args.freeze:
        return
    if args.prepare:
        from tools.prepare import _prepare_day

        for day in DAYS:
            _prepare_day(day, freeze)
        return
    books = Library(allowed_days=DAYS)
    books.verify_inputs(DAYS, rebuild=True)
    protocol.check_editions(freeze, books, DAYS)
    if args.select:
        with StudyLog("transfer_choices", vars(args), enabled=True) as log:
            schedule = _schedule(books, freeze, variants, log)
            log.result = schedule
            delivery.write(DOCS / transfer.SCHEDULE, acquire.canonical(schedule) + b"\n")
        print("Sealed all choices", schedule["digest"])
        return
    schedule = studies._read(books, transfer.SCHEDULE)
    transfer.same(schedule, transfer.plan(freeze, books, schedule["decisions"]), "schedule")
    with StudyLog("transfer_study", vars(args), enabled=True) as log:
        rows = _measure(books, variants, schedule, log, check=args.check)
        report = transfer.report(freeze, schedule, rows)
        log.result = report
        if Library(allowed_days=DAYS).identity(DAYS) != report["identity"]:
            raise ValueError("News changed during the extra-date study")
        if args.write:
            delivery.write(DOCS / transfer.REPORT, acquire.canonical(report) + b"\n")
        else:
            transfer.same(studies._read(books, transfer.REPORT), report, "full transfer replay")
        transfer.same(transfer.publication(Library())[1], report, "dashboard report")
    print("Five groups minus access", report["summary"]["overall"]["contrasts"]["access"])
    print("PASS", report["digest"])


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    for name, help_text in (
        ("freeze", "save probabilities before either index is read"),
        ("prepare", "collect both editions with the pinned parser"),
        ("select", "commit all 512 sets of choices without running readers"),
        ("write", "play committed choices, resuming from benchmarks.json"),
        ("check", "reconstruct and replay the complete study offline"),
    ):
        mode.add_argument("--" + name, action="store_true", help=help_text)
    args = parser.parse_args(argv)
    with local.owner(protocol.WORK):
        _run(args)


if __name__ == "__main__":
    main()
