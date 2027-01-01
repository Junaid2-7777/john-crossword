"""Check benchmarks.json, import old journals or inventory the original published reports."""

from __future__ import annotations

import argparse
import json
import sqlite3
from collections import Counter
from contextlib import ExitStack, closing
from pathlib import Path

from engine.history import STATUS, _unpack
from engine.ledger import Ledger
from engine.recording import _batch, execution_id, sync_file, validate_config, validate_rounds
from news.edition import digest

ROOT = Path(__file__).resolve().parents[1]


def _sources(stack, journals):
    sources = {}
    for path in journals:
        conn = stack.enter_context(
            closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True, timeout=10))
        )
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA query_only=ON")
        for meta in conn.execute(
            "SELECT id,kind,identity,created,config,done,total,plays,attempts,status,summary "
            "FROM runs WHERE source='local'"
        ):
            uid = execution_id(meta)
            if uid not in sources or sources[uid][1]["done"] < meta["done"]:
                sources[uid] = (conn, meta)
    return sources


def _ten_days(states, event, data):
    """Verify the scores of each written offset and match a complete set to the study."""
    if event not in {"study-progress", "study"}:
        return
    name = data["run_id"]
    if event == "study-progress":
        from tools.ten_day_study import trial_counts

        rows = data["scores"]
        played, attempted = trial_counts(rows)
        saved = states.setdefault(
            name, {"trials": [], "scores": [], "plays": 0, "attempts": 0, "total": data["total"]}
        )
        saved["plays"] += played
        saved["attempts"] += attempted
        saved["scores"].append(digest(rows))
        saved["trials"].append(data["trial_digest"])
        if (
            not len(saved["scores"]) == data["done"] <= data["total"] == saved["total"]
            or saved["scores"][-1] != data["score_digest"]
            or saved["plays"] != data["actual_plays"]
            or saved["attempts"] != data["actual_attempts"]
        ):
            raise ValueError("Ten-day study checkpoint differs from its scores")
        return
    result = data["result"]
    saved = states.pop(name, None)
    if (
        not saved
        or saved["total"] != result["trials"]
        or saved["total"] != len(saved["scores"])
        or saved["trials"] != result["trial_hashes_by_offset"]
        or digest(saved["scores"]) != result["score_table_digest"]
        or saved["plays"] != result["actual_plays"]
        or saved["attempts"] != result["actual_attempts"]
    ):
        raise ValueError("Ten-day study report differs from the recorded trials")


def check(ledger, journals=(), *, archives=None):
    """Stream the checksum chain once. Cross-check each supplied SQLite journal in small pages."""
    runs = {}
    events = Counter()
    ten_days = {}
    if archives is not None:
        from tools.benchmark_coverage import Coverage

        coverage = Coverage(archives)

    def visit(item):
        event, data = item["event"], item["data"]
        events[event] += 1
        if archives is not None:
            coverage.visit(item)
        if data.get("tool") == "ten_day_study" and data.get("mode") == "write":
            _ten_days(ten_days, event, data)
        if event not in ("run", "rounds", "state", "stage"):
            return
        uid = data["run"]
        if event == "run":
            if uid in runs or execution_id({**data, "id": data["journal_id"]}) != uid:
                raise ValueError("Duplicate or misidentified execution")
            validate_config(data["config"], data["kind"], data["total"])
            runs[uid] = {
                "config": data["config"],
                "origin": data["origin"],
                "total": data["total"],
                "through": 0,
                "plays": 0,
                "attempts": 0,
                "status": None,
            }
        if uid not in runs:
            raise ValueError("Missing benchmark start")
        current = runs[uid]
        if event == "stage":
            return
        if event == "rounds":
            validate_rounds(data, current)
            if uid in sources:
                db, meta = sources[uid]
                rows, _, _, signature = _batch(db, meta["id"], data["first"], data["through"])
                if rows != data["rows"] or signature != data["source_digest"]:
                    raise ValueError("Saved rounds differ from SQLite")
        if any(data[k] != current[k] for k in ("through", "plays", "attempts")):
            raise ValueError("Benchmark counters do not add up")
        if event == "state":
            if data["status"] not in STATUS or current["status"] == "completed":
                raise ValueError("Invalid benchmark status")
            current["status"] = data["status"]
            if current["status"] == "completed":
                if current["through"] != current["total"]:
                    raise ValueError("Premature benchmark completion")
                if uid in sources and data["summary"] != _unpack(sources[uid][1]["summary"]):
                    raise ValueError("Completed result differs from SQLite")

    with ExitStack() as stack:
        sources = _sources(stack, journals)
        summary = ledger.check(visit)
        for uid, (_, meta) in sources.items():
            if uid not in runs:
                raise ValueError("Unlogged execution in the supplied journal")
            actual = runs[uid]
            if (
                any(actual[k] != meta[k] for k in ("plays", "attempts", "total", "status"))
                or actual["through"] != meta["done"]
                or actual["config"] != json.loads(meta["config"])
            ):
                raise ValueError("The supplied journal and benchmarks.json are at different checkpoints")

    def count(rows):
        return {
            "runs": len(rows),
            "rounds": sum(x["through"] for x in rows),
            "plays": sum(x["plays"] for x in rows),
            "attempts": sum(x["attempts"] for x in rows),
        }

    return {
        **summary,
        **({"published": coverage.finish()} if archives is not None else {}),
        "matched_journals": len(sources),
        "by_event": dict(events),
        "by_origin": {
            origin: count([r for r in runs.values() if r["origin"] == origin])
            for origin in sorted({r["origin"] for r in runs.values()})
        },
        "status": dict(Counter(r["status"] for r in runs.values())),
        "journal_totals": count(list(runs.values())),
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    for name in ("check", "sync"):
        cmd = commands.add_parser(name)
        if name == "check":
            cmd.add_argument(
                "--git-history",
                action="store_true",
                help="check each first-parent version of benchmarks.json against the current event bytes",
            )
            cmd.add_argument(
                "--archives",
                action="store_true",
                help="match every published result archive and study report to the original measurements",
            )
        cmd.add_argument(
            "--journal",
            type=Path,
            action="append",
            default=[],
            required=name == "sync",
            help="path to history.sqlite3 (repeatable)",
        )
    commands.add_parser("published", help="Import original historical evidence from a full Git clone")
    args = parser.parse_args(argv)
    ledger = Ledger()
    try:
        if args.action == "published":
            from tools import benchmark_history

            print("Events added", benchmark_history.backfill(ledger, ROOT))
        if args.action == "sync":
            print("Events added", sum(sync_file(ledger, path) for path in args.journal))
        if not ledger.path.is_file():
            raise ValueError("Missing benchmarks.json")
        archives = None
        if getattr(args, "archives", False):
            from engine.library import Library

            archives = Library(allowed_days=())
        summary = check(ledger, getattr(args, "journal", ()), archives=archives)
        if getattr(args, "git_history", False):
            from tools.benchmark_versions import verify_versions

            summary["git_history"] = verify_versions(ROOT, ledger, summary["events"])
        print(json.dumps(summary, indent=2))
    except (KeyError, ValueError, OSError, RuntimeError, sqlite3.Error) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
