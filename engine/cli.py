"""Local browser launcher and the commands used to reproduce a run."""

from __future__ import annotations

import argparse
import contextlib
import http.client
import os
import re
import shlex
import sqlite3
import sys
import time
from pathlib import Path

from solver.referee import PERSONAS

from . import delivery, jobs, local, suite, verification
from .history import ACTIVE
from .ledger import Ledger
from .library import BUDGETS, ROOT, Library


def parser():
    p = argparse.ArgumentParser(
        prog="python run.py",
        description="Open John Crossword on this computer or run a reproducible experiment offline.",
    )
    p.add_argument("--no-browser", action="store_true", help="print the local URL without opening it")
    p.add_argument("--port", type=int, help="localhost port (default 8787 with automatic fallback)")
    p.add_argument("--home", type=Path, default=local.DEFAULT_HOME, help="local journal directory")
    commands = p.add_subparsers(dest="command", metavar="command")
    commands.add_parser("verify", help="rebuild clue banks and check the published plays and JSON files")
    for name, description in (
        ("train", "learn from five days, then run five independent controls"),
        ("reproduce", "rerun the five rounds and three finals and compare report hashes"),
        ("practice", "create and play a practice crossword with fresh readers"),
        ("benchmark", "run paired five-round development trials"),
        ("resume", "continue a saved local experiment"),
    ):
        task = commands.add_parser(name, help=description, description=description)
        task.add_argument("--out", type=Path, help="export directory (default runs/<run id>)")
        if name == "resume":
            task.add_argument("run_id", help="ID of the interrupted job")
        if name in {"practice", "benchmark"}:
            task.add_argument("--seed", type=int, default=0)
            task.add_argument("--budget", choices=BUDGETS, default="full", help="articles per topic")
            task.add_argument("--sample", type=int, default=16, help="layouts sampled per puzzle")
        if name == "practice":
            task.add_argument("day", nargs="?", default="2026-12-18", help="development date YYYY-MM-DD")
        if name == "benchmark":
            task.add_argument(
                "--trials", type=int, default=10, help="sequences of five rounds (1 to 100000)"
            )
            task.add_argument("--block", default="all", help="all, 2026-12-11 or 2026-12-16")
            task.add_argument(
                "--refresh",
                type=int,
                default=suite.DEFAULT_REFRESH,
                help="new grid search every N trials per date block (default 25, 0 for a fixed pool)",
            )
    return p


def specification(args):
    match args.command:
        case "train":
            return {"kind": "training"}
        case "resume":
            if not re.fullmatch(r"run-[a-f0-9]{16}", args.run_id):
                raise ValueError("Use a local run ID as shown in the experiment history")
            return None
        case "practice":
            options = {"kind": "practice", "day": args.day}
        case "benchmark":
            options = {
                "kind": "suite",
                "trials": args.trials,
                "block": args.block,
                "refresh": args.refresh,
            }
        case _:
            raise ValueError("Unknown experiment")
    return {**options, "seed": args.seed, "budget": args.budget, "sample_size": args.sample}


def _scores(scores):
    return " / ".join(str(scores[who]) for who in PERSONAS)


def log_round(event):
    if event["event"] == "completed":
        print(
            f"{event['puzzle_id']:12}   {event['date']}   {_scores(event['result']['metrics']['solved'])}",
            flush=True,
        )


def _resume_hint(key, args):
    """Preserve the exact run location, including a custom journal or export path."""

    def quote(path):
        if os.name == "nt":
            return "'" + str(path).replace("'", "''") + "'"
        return shlex.quote(str(path))

    home = "" if args.home == local.DEFAULT_HOME else f" --home {quote(args.home)}"
    out = "" if args.out is None else f" --out {quote(args.out)}"
    return f"python run.py{home} resume {key}{out}"


def _watch(key, live, status, interrupt, args):
    print(f"Run {key}   Scores in sports, entertainment, current affairs order", flush=True)
    last, checkpoint = None, 0
    try:
        while True:
            item = live()
            if item and item["id"] == key:
                current = item.get("phase"), item.get("date"), item.get("done")
                if item["status"] == "failed":
                    raise ValueError(item["error"] or "Experiment failed")
                if current != last:
                    last = current
                    if item["status"] == "preparing":
                        print("Preparing", item.get("date", "the library"), flush=True)
                    elif item.get("scores") and (
                        item["total"] <= 25 or time.monotonic() - checkpoint >= 2
                    ):
                        checkpoint = time.monotonic()
                        print(
                            f"{item['phase']:10} {item['done']:>5}/{item['total']}   {item['date']}"
                            f"   {_scores(item['scores'])}   {item['plays']:,} plays",
                            flush=True,
                        )
            if not item or item["id"] != key or item["status"] not in ACTIVE:
                saved = status()
                if saved["status"] not in ACTIVE:
                    break
            time.sleep(0.15)
    except KeyboardInterrupt:
        with contextlib.suppress(ValueError, jobs.Busy):
            interrupt()
        print(f"\nStopped. Continue with {_resume_hint(key, args)}")
        raise
    if saved["status"] != "completed":
        raise ValueError(saved["error"] or f"Experiment {saved['status']}")
    print(
        f"Completed {saved['done']:,} {'puzzle' if saved['done'] == 1 else 'puzzles'}, "
        f"{saved['plays']:,} reader plays, "
        f"{saved['attempts']:,} attempts in {saved['elapsed']:.2f} s."
    )
    return saved


def _run_here(args, spec, library):
    with local.owner(args.home), contextlib.closing(local.open_history(args.home, "command")) as store:
        manager = jobs.Manager(library, store)
        try:
            if spec:
                key = manager.submit(spec)
            else:
                key = args.run_id
                manager.control(key, "resume")
            _watch(key, manager.live, lambda: store.get(key), manager.close, args)
            result = store.get(key, detail=True)
            report = result.pop("report")
            return result, report
        finally:
            manager.close()


def _run_there(args, spec, library):
    client = local.Client(args.home, library)
    if spec:
        key = client.request("/api/runs", spec)["id"]
    else:
        key = args.run_id
        client.request(f"/api/runs/{key}/resume", {})
    path = f"/api/runs/{key}"
    print("Using the open dashboard at", client.url)
    meta = _watch(
        key,
        lambda: client.request("/api/live")["live"],
        lambda: client.request(path),
        lambda: client.request(path + "/cancel", {}),
        args,
    )
    report = client.request(path + "/report.json") if meta["kind"] != "suite" else None
    return meta, report


def _reproduce(args, library):
    with verification.record_check(Ledger(), "reproduce") as checked:

        def observe(event):
            log_round(event)
            if event["event"] == "completed":
                metrics = event["result"]["metrics"]
                checked.append(
                    {
                        "puzzle": event["puzzle_id"],
                        "date": event["date"],
                        "scores": metrics["solved"],
                        "attempts": metrics["attempts"],
                    }
                )

        training, finals = delivery.reproduce(library, on_event=observe)
        checked.append({"training": training["digest"], "finals": finals["digest"]})
    folder = args.out or ROOT / "runs" / ("replay-" + finals["digest"][:12])
    delivery.export(training, folder, finals=finals)
    print("PASS  Both reports match. The three final puzzles passed the original checker.")
    return folder


def _experiment(args, library):
    spec = specification(args)
    try:
        meta, report = _run_here(args, spec, library)
    except local.InUse:
        meta, report = _run_there(args, spec, library)
    folder = args.out or ROOT / "runs" / meta["id"]
    if report:
        delivery.export(report, folder)
        for row in report["rounds"]:
            print(row["date"], _scores(row["metrics"]["solved"]))
    else:
        delivery.write(folder / "summary.json", delivery.pretty(meta))
    if "explanation" in (meta["summary"] or {}):
        print(meta["summary"]["explanation"])
    return folder


def dispatch(args):
    if args.command is None:
        local.serve(args.home, port=args.port, browser=not args.no_browser)
        return
    library = Library()
    if args.command == "verify":
        verification.check_release(library, ledger=Ledger())
        return
    if args.command == "reproduce":
        folder = _reproduce(args, library)
    else:
        folder = _experiment(args, library)
    print("Saved in", folder.resolve())


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    try:
        dispatch(parser().parse_args(argv))
    except sqlite3.Error as exc:
        print(
            "John Crossword could not access the local journal.",
            str(exc),
            "Keep the journal, check free space and write access, then restart.",
            file=sys.stderr,
        )
        return 1
    except (LookupError, ValueError, RuntimeError, OSError, http.client.HTTPException) as exc:
        print("John Crossword:", str(exc), file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        return 130
    return 0
