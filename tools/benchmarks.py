"""Check benchmarks.json, import old journals or inventory the original published reports."""

from __future__ import annotations

import argparse
import json
import sqlite3
from collections import Counter
from contextlib import ExitStack, closing
from pathlib import Path

from engine.history import STATUS, _unpack
from engine.ledger import COLUMNS, Ledger
from engine.recording import _batch, execution_id, sync_file

ROOT = Path(__file__).resolve().parents[1]


def _scores(values):
    return (
        isinstance(values, list)
        and len(values) == 3
        and all(type(s) is int and 0 <= s <= 8 for s in values)
    )


def _rounds(data, current):
    rows = data["rows"]
    first, through = data["first"], data["through"]
    if first != current["through"] + 1 or not rows or len(rows) != through - first + 1:
        raise ValueError("Missing or repeated benchmark round")
    if current["status"] == "completed" or through > current["total"]:
        raise ValueError("Round beyond the end of the run")
    for position, row in enumerate(rows, first):
        if len(row) != len(COLUMNS):
            raise ValueError("Invalid round columns")
        trial, turn, day, learning, fixed, changed, plays, attempts = row[:8]
        cfg = current["config"]
        if cfg["kind"] == "suite":
            expected = ((position - 1) // 5 + 1, (position - 1) % 5 + 1)
        else:
            expected = (1, position)
        if (trial, turn) != expected or day not in cfg["days"]:
            raise ValueError("Benchmark date or sequence differs")
        if not _scores(learning) or (fixed is not None and not _scores(fixed)):
            raise ValueError("Invalid scores")
        if cfg["kind"] == "suite" and (
            fixed is None
            or type(changed) is not bool
            or plays != (6 if changed else 3)
            or (not changed and fixed != learning)
        ):
            raise ValueError("Invalid paired scores")
        if plays not in (3, 6) or not plays <= attempts <= 8 * plays:
            raise ValueError("Invalid reader counts")
        current["plays"] += plays
        current["attempts"] += attempts
    current["through"] = through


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


def check(ledger, journals=()):
    """Stream the checksum chain once. Cross-check each supplied SQLite journal in small pages."""
    runs = {}
    events = Counter()

    def visit(item):
        event, data = item["event"], item["data"]
        events[event] += 1
        if event not in ("run", "rounds", "state", "stage"):
            return
        uid = data["run"]
        if event == "run":
            if uid in runs or execution_id({**data, "id": data["journal_id"]}) != uid:
                raise ValueError("Duplicate or misidentified execution")
            if data["kind"] != data["config"]["kind"] or data["total"] < 1:
                raise ValueError("Invalid benchmark specification")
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
            _rounds(data, current)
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
        print(json.dumps(check(ledger, getattr(args, "journal", ())), indent=2))
    except (KeyError, ValueError, OSError, RuntimeError, sqlite3.Error) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
