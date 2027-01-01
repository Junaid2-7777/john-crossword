"""Reconstruct both choices and count how clue order affects each recorded reader."""

from __future__ import annotations

import argparse
import gzip
import io
import json
from hashlib import sha256
from pathlib import Path
from time import monotonic

from creator import policy
from engine import delivery, history, jobs, local, order_effect, rate_scores, studies, suite
from engine.library import DEVELOPMENT, ROOT, Library
from news.acquire import canonical
from news.edition import digest
from solver.referee import PERSONAS
from tools import learning_breakdown, order_counts, order_table, rate_study
from tools.benchmark_study import StudyLog

_PERIOD = 10
_LIMIT = 32 * 1024 * 1024


def _fingerprint(source):
    modules = (
        __file__,
        order_effect.__file__,
        order_counts.__file__,
        order_table.__file__,
        rate_study.__file__,
    )
    hashes = [sha256(Path(p).read_bytes().replace(b"\r\n", b"\n")).hexdigest() for p in modules]
    return digest([source, hashes])


def _prefix(ledger, token, trials):
    """Import complete, successive trial batches only. Recheck every reference in Table.add."""
    saved = []

    def visit(event):
        fields = event["data"]
        if (
            event["event"] != "study-progress"
            or fields.get("tool") != "order_study"
            or fields.get("mode") != "write"
            or fields.get("token") != token
        ):
            return
        batch = fields.get("rows")
        if (
            not isinstance(batch, list)
            or not batch
            or fields.get("done") != len(saved) + len(batch)
            or fields.get("total") != trials
            or fields["done"] > trials
        ):
            raise ValueError("Missing or conflicting order-study checkpoint")
        saved.extend(canonical(row) for row in batch)

    ledger.check(visit)
    return saved


def _reconstruct(editions, trial, headers, config):
    index = trial % len(config["blocks"])
    offset = suite.search_offset(trial, len(config["blocks"]), config["refresh"])
    state = policy.initial_state()
    choices = []
    for step, (edition, header) in enumerate(zip(editions, headers, strict=True), 1):
        pair = suite._pair(
            edition,
            edition.manifest,
            state,
            trial=trial,
            block_index=index,
            round_number=step,
            seed=config["seed"],
            sample_size=config["sample_size"],
            isolated=False,
            detailed=True,
            offset=offset,
        )
        if history.header(pair["record"]) != header:
            raise ValueError("Original paired choice, trace or state failed to reproduce")
        # Only the real practice reader's attempts advance this state. Order analysis
        # starts after all five original pairs have been reconstructed.
        state = pair["state_after"]
        if step > 1:
            choices.append((edition, pair))
    return choices


def _read(path):
    with gzip.open(path, "rb") as file:
        content = file.read(_LIMIT + 1)
    if len(content) > _LIMIT or not content.endswith(b"\n"):
        raise ValueError("Unexpected order table size or missing final line")
    return content


def _compute(library, package, source, log, *, write, replay, path, progress=print):
    config = source["config"]
    trials = config["trials"]
    if write:
        token = _fingerprint(source)
        saved = _prefix(log.ledger, token, trials)
        if saved:
            progress(f"Checking {len(saved):,} previously recorded trials")
    elif replay:
        saved = []
    else:
        archived = _read(path)
        saved = archived.splitlines()
        if len(saved) != trials:
            raise ValueError("The archived order table has missing or extra trials")

    totals = order_table.Table()
    captures = {}
    batch = []
    plays = attempts = 0
    data = io.BytesIO()
    start = monotonic()
    for trial, headers in zip(range(trials), rate_study._frames(package), strict=True):
        if trial < len(saved):
            row = json.loads(saved[trial])
        else:
            editions = rate_study._books(library, config, trial, captures)
            choices = _reconstruct(editions, trial, headers, config)
            row = totals.capture(headers, choices)
            if write:
                batch.append(row)
        totals.add(row, headers)
        data.write(canonical(row) + b"\n")
        plays += sum(h["plays"] for h in headers)
        attempts += sum(h["attempts"] for h in headers)
        done = trial + 1
        if trial >= len(saved) and (done == 1 or done % _PERIOD == 0 or done == trials):
            if write:
                log.order_batch(token, done, trials, plays, attempts, batch)
                batch = []
            else:
                log.progress(done, trials, plays, attempts)
            if done == 1 or done % 50 == 0 or done == trials:
                progress(
                    f"{done:,}/{trials:,} trials  {len(totals.boards):,} distinct boards  "
                    f"{monotonic() - start:.1f} s"
                )
    if (
        batch
        or len(saved) > trials
        or totals.trials != trials
        or plays != package["meta"]["plays"]
        or attempts != package["meta"]["attempts"]
    ):
        raise ValueError("Incomplete practice reconstruction")
    raw = data.getvalue()
    if not write and not replay and raw != archived:
        raise ValueError("The archived order table is not in its original canonical form")
    report = {
        "source": source,
        "trials": trials,
        "reader_order": list(PERSONAS),
        "distinct_boards": len(totals.boards),
        "replayed_plays": plays,
        "replayed_attempts": attempts,
        "table_digest": sha256(raw).hexdigest(),
        **totals.stats.report(),
    }
    if report["pairs"] != trials * (suite.ROUNDS - 1) or report["orders_per_reader"] != 40320:
        raise ValueError("Incorrect comparison size")
    return {**report, "digest": digest(report)}, raw


def verify_table(library, source, package, report):
    """Recount the archived distributions against every paired header, without playing."""
    expected, _ = _compute(
        library,
        package,
        source,
        None,
        write=False,
        replay=False,
        path=studies._path(library, "docs", "build", order_table.TABLE),
    )
    if canonical(expected) != canonical(report):
        raise ValueError("Order study differs from the distributions or full-reading run")


def _execute(args, log):
    library = Library(allowed_days=DEVELOPMENT)
    package = jobs.read_bundle(library, rate_scores.RUN)
    source = learning_breakdown._source(studies._read(library, "scale_registered.json"), package)
    if library.identity(DEVELOPMENT) != source["identity"]:
        raise ValueError("Expected the registered full-reading practice editions")
    if args.write or args.replay:
        library.verify_inputs(DEVELOPMENT, rebuild=True)
    docs = library.data.parent / "docs" / "build"
    path = studies._path(library, "docs", "build", order_table.TABLE)
    report, raw = _compute(
        library,
        package,
        source,
        log,
        write=args.write,
        replay=args.replay,
        path=path,
        progress=lambda line: print(line, flush=True),
    )
    log.result = report
    if Library(allowed_days=DEVELOPMENT).identity(DEVELOPMENT) != source["identity"]:
        raise ValueError("Practice editions changed during analysis")
    story = order_counts.markdown(report).encode()
    book = docs / order_table.REPORT
    note = docs / "order_study.md"
    if args.write:
        if len(raw) > _LIMIT:
            raise ValueError("Order table exceeds the supported size")
        if not path.exists():
            delivery.write(path, gzip.compress(raw, compresslevel=6, mtime=0))
        elif _read(path) != raw:
            raise ValueError("Refusing to overwrite a different order analysis")
        delivery.write(book, delivery.pretty(report))
        delivery.write(note, story)
    if (
        canonical(json.loads(book.read_bytes())) != canonical(report)
        or note.read_bytes().replace(b"\r\n", b"\n") != story
        or _read(path) != raw
    ):
        raise ValueError("The order study differs from the published files")
    print("PASS", report["digest"])


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--write", action="store_true", help="Rebuild and measure all practice pairs")
    mode.add_argument("--check", action="store_true", help="Recount the published distributions")
    parser.add_argument("--replay", action="store_true", help="Reconstruct all original plays as well")
    args = parser.parse_args(argv)
    if args.replay and not args.check:
        parser.error("--replay requires --check")
    with (
        local.owner(ROOT / ".work" / "order-study"),
        StudyLog("order_study", vars(args), enabled=__name__ == "__main__") as log,
    ):
        _execute(args, log)


if __name__ == "__main__":
    main()
