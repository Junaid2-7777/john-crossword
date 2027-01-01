"""Append committed experiment results to the shared benchmark history."""

from __future__ import annotations

import hashlib
import json
import logging
import re
import sqlite3
import time
from contextlib import closing
from pathlib import Path

from news.edition import digest

from .history import STATUS, History, _read_header, _unpack
from .ledger import COLUMNS, ORDER, ConcurrentUpdate, Ledger

_IMPORT_LIMIT = 5000
_BATCH_SIZE = 500


def validate_config(cfg, kind, total):
    if not isinstance(cfg, dict) or set(cfg) - {
        "days",
        "blocks",
        "block",
        "trials",
        "refresh",
        "budget",
        "sample_size",
        "kind",
        "seed",
        "send_date",
        "training_digest",
    }:
        raise ValueError("Unsupported journal configuration")
    days = cfg.get("days")
    counts = {"practice": 1, "training": 5, "audit": 2, "finals": 3}
    if kind == "suite" and type(cfg.get("trials")) is int:
        counts["suite"] = 5 * cfg["trials"]
    if (
        kind != cfg.get("kind")
        or not isinstance(days, list)
        or not days
        or not all(isinstance(d, str) and re.fullmatch(r"\d{4}-\d\d-\d\d", d) for d in days)
        or total != counts.get(kind)
        or type(total) is not int
        or total < 1
        or cfg.get("budget", "full") not in ("10", "100", "full")
    ):
        raise ValueError("Invalid benchmark specification")
    if any(
        k in cfg and cfg[k] is not None and type(cfg[k]) is not int
        for k in ("trials", "seed", "refresh", "sample_size")
    ):
        raise ValueError("Invalid numerical benchmark settings")
    if "block" in cfg and cfg["block"] not in ("all", *days):
        raise ValueError("Unknown date block")
    if "blocks" in cfg and (
        not isinstance(cfg["blocks"], list)
        or any(not isinstance(group, list) for group in cfg["blocks"])
        or [d for group in cfg["blocks"] for d in group] != days
    ):
        raise ValueError("Invalid date blocks")
    if "training_digest" in cfg and not re.fullmatch("[0-9a-f]{64}", cfg["training_digest"]):
        raise ValueError("Invalid training identity")
    if "send_date" in cfg and not re.fullmatch(r"\d{4}-\d\d-\d\d", cfg["send_date"]):
        raise ValueError("Invalid delivery date")


def _scores(values):
    return (
        isinstance(values, list)
        and len(values) == 3
        and all(type(s) is int and 0 <= s <= 8 for s in values)
    )


def validate_rounds(data, current):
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


def execution_id(meta):
    """A copied journal is the same execution. A rerun with the same settings is new."""
    return digest([meta["id"], meta["created"], meta["identity"]])[:24]


def round_values(view):
    def scores(name):
        mapping = view.get(name)
        return [mapping[k] for k in ORDER] if mapping else None

    # Some early journals predate early-stop counts, layout seeds and skip counts.
    return [
        view["trial"],
        view["round"],
        view["date"],
        scores("scores"),
        scores("control_scores"),
        view.get("changed"),
        view["plays"],
        view["attempts"],
        view["gave_up"],
        view.get("early_stops"),
        view.get("skipped"),
        view.get("layout_seed"),
        view["choice_id"][:16],
    ]


def _batch(db, key, first, last):
    items = db.execute(
        "SELECT position,header FROM items WHERE run_id=? AND position BETWEEN ? AND ? "
        "ORDER BY position",
        (key, first, last),
    ).fetchall()
    if len(items) != last - first + 1:
        raise ValueError("Missing benchmark results in the journal")
    rows = []
    content = hashlib.sha256()
    plays = attempts = 0
    for expected, (position, raw) in enumerate(items, first):
        view = _read_header(raw)
        if position != expected or view["position"] != expected:
            raise ValueError("Out-of-order benchmark result")
        rows.append(round_values(view))
        plays += view["plays"]
        attempts += view["attempts"]
        content.update(bytes.fromhex(view["digest"]))
    return rows, plays, attempts, content.hexdigest()


def _stages(db, key, uid):
    """Formal plays commit to SQLite before their paired rows. Keep these checkpoints too."""
    for puzzle, decision, result in db.execute(
        "SELECT puzzle,decision,result FROM seals WHERE run_id=? ORDER BY puzzle", (key,)
    ):
        for raw in (decision, result):
            if raw is None:
                continue
            event = _unpack(raw)
            data = {k: event[k] for k in ("phase", "round", "date", "event")}
            data.update(run=uid, puzzle=puzzle, source_digest=digest(event))
            if event["event"] == "sealed":
                data["choice"] = event["choice"]["id"]
            else:
                metrics = event["result"]["metrics"]
                data.update(
                    scores=[metrics["solved"][who] for who in ORDER], attempts=metrics["attempts"]
                )
            yield f"{uid}:{puzzle}:{event['event']}", "stage", data


def _read_batch(db, key, current, last):
    first = current["through"] + 1
    rows, played, tried, source = _batch(db, key, first, last)
    return {
        "first": first,
        "through": last,
        "rows": rows,
        "source_digest": source,
        "plays": current["plays"] + played,
        "attempts": current["attempts"] + tried,
    }


def _verify_prefix(ledger, db, meta, uid, cursor):
    """A copied journal must agree with every saved batch before it can extend the log."""
    batches, summary = ledger.run_prefix(uid, cursor)
    current = {"through": 0, "plays": 0, "attempts": 0}
    for last, signature in batches:
        current = _read_batch(db, meta["id"], current, last)
        if digest(["rounds", {"run": uid, **current}]) != signature:
            raise ValueError("Saved rounds differ from the journal prefix")
    if cursor.get("status") == meta["status"] == "completed" and summary != _unpack(meta["summary"]):
        raise ValueError("Completed summary differs from the journal")


def _validated_batches(db, meta, cfg, cursor):
    current = {
        "through": 0,
        "plays": 0,
        "attempts": 0,
        "status": None,
        **cursor,
        "config": cfg,
        "total": meta["total"],
    }
    while current["through"] < meta["done"]:
        last = min(meta["done"], current["through"] + _BATCH_SIZE)
        batch = _read_batch(db, meta["id"], current, last)
        validate_rounds(batch, current)
        yield batch
    if (current["plays"], current["attempts"]) != (meta["plays"], meta["attempts"]):
        raise ValueError("Benchmark counts disagree with the journal")


def _sync(ledger, db, key, origin, verified):
    """Take a high-water mark and only read those already committed result rows."""
    meta = db.execute(
        "SELECT id,kind,config,identity,status,created,updated,elapsed,total,done,"
        "plays,attempts,summary FROM runs WHERE source='local' AND id=?",
        (key,),
    ).fetchone()
    if meta is None:
        return 0
    cfg = json.loads(meta["config"])
    validate_config(cfg, meta["kind"], meta["total"])
    if (
        meta["status"] not in STATUS
        or not 0 <= meta["done"] <= meta["total"]
        or (meta["status"] == "completed" and meta["done"] != meta["total"])
    ):
        raise ValueError("Invalid benchmark status")
    uid = execution_id(meta)
    cursor = ledger.cursor(uid)
    if cursor and cursor["configuration"] != digest(cfg):
        raise ValueError("Journal settings changed for an existing run")
    done = meta["done"]
    through = cursor.get("through", 0)
    if through > done:
        # A stale copy of a journal must never roll back a more recent checkpoint.
        return 0
    if cursor and (
        cursor["total"] != meta["total"] or (cursor.get("status") == "completed" and through != done)
    ):
        raise ValueError("Incompatible benchmark journal")
    # One RecordingHistory owns its SQLite file. Verify again on restart, after
    # another publisher advances the cursor, and on every explicit import.
    completed = cursor.get("status") == "completed"
    if through and (verified is None or verified.get(uid) != (through, completed)):
        _verify_prefix(ledger, db, meta, uid, cursor)
    events = []
    if not cursor:
        events.append(
            (
                f"{uid}:run",
                "run",
                {
                    "run": uid,
                    "journal_id": key,
                    "origin": origin,
                    "kind": meta["kind"],
                    "config": cfg,
                    "identity": meta["identity"],
                    "created": meta["created"],
                    "total": meta["total"],
                    "through": 0,
                    "plays": 0,
                    "attempts": 0,
                },
            )
        )
    if meta["kind"] in ("training", "audit", "finals") and cursor.get("status") != "completed":
        events.extend(_stages(db, key, uid))
    added, held = 0, 0
    if done - through > _IMPORT_LIMIT:
        # Validate the entire previously unlogged suffix before publishing a chunk.
        for _ in _validated_batches(db, meta, cfg, cursor):
            pass
    for batch in _validated_batches(db, meta, cfg, cursor):
        events.append((f"{uid}:from:{batch['first']}", "rounds", {"run": uid, **batch}))
        held += len(batch["rows"])
        if held >= _IMPORT_LIMIT and batch["through"] < done:
            added += ledger.add_many(events, expected=(uid, cursor))
            cursor = ledger.cursor(uid)
            if cursor["through"] != batch["through"]:
                raise ConcurrentUpdate("Benchmark advanced during import")
            events, held = [], 0
    # A backup taken between the final add and finish can reopen as interrupted
    # with a *later* timestamp. A completed execution is permanently terminal.
    if completed:
        if verified is not None and meta["status"] == "completed":
            verified[uid] = (done, True)
        return 0
    if cursor.get("status") != meta["status"] and (
        not cursor or meta["status"] == "completed" or cursor.get("updated", "") <= meta["updated"]
    ):
        data = {
            "run": uid,
            "through": done,
            "status": meta["status"],
            "plays": meta["plays"],
            "attempts": meta["attempts"],
            "updated": meta["updated"],
            "elapsed": meta["elapsed"],
        }
        if meta["status"] == "completed":
            data["summary"] = _unpack(meta["summary"])
        events.append((f"{uid}:state:{digest(data)[:24]}", "state", data))
    if events:
        added += ledger.add_many(events, expected=(uid, cursor))
    if verified is not None:
        verified[uid] = (done, meta["status"] == "completed")
    return added


def sync_job(ledger: Ledger, db, key: str, origin: str, *, verified=None) -> int:
    for _ in range(3):
        try:
            return _sync(ledger, db, key, origin, verified)
        except ConcurrentUpdate:
            continue
    raise ConcurrentUpdate("The worker is already publishing this execution")


def sync_all(ledger, db, origin, *, verified=None):
    keys = db.execute("SELECT id FROM runs WHERE source='local' ORDER BY created,id").fetchall()
    added, failure = 0, None
    for (key,) in keys:
        try:
            added += sync_job(ledger, db, key, origin, verified=verified)
        except Exception as exc:
            # One damaged historical job must not suppress the current experiment.
            if failure is None:
                failure = exc
    if failure is not None:
        raise failure
    return added


def sync_file(ledger: Ledger, path: Path, origin="import") -> int:
    """Never acquire journal ownership, install references or interrupt a running job."""
    with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True, timeout=10)) as db:
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA query_only=ON")
        return sync_all(ledger, db, origin)


class RecordingHistory(History):
    """Write SQLite first, then publish its committed high-water mark to benchmarks.json."""

    def __init__(self, path, *, origin="local", ledger=None):
        self.ledger = ledger if ledger is not None else Ledger()
        self.origin = origin
        self.recording_error = None
        self._checkpoint = 0.0
        self._verified = {}
        super().__init__(path)
        self._publish()

    def _publish(self, key=None):
        with self._lock:
            try:
                if key is None or self.recording_error:
                    sync_all(self.ledger, self.db, self.origin, verified=self._verified)
                else:
                    sync_job(self.ledger, self.db, key, self.origin, verified=self._verified)
            except Exception as exc:
                # Do not turn an already committed run into a failed run or lose the
                # original result. Retry from SQLite at the next checkpoint / launch.
                if not self.recording_error:
                    logging.warning("Benchmark log update deferred. Results are in SQLite. %s", exc)
                self.recording_error = "Benchmark log update pending. The journal retains all results."
            else:
                self.recording_error = None
            self._checkpoint = time.monotonic()

    def replay_page(self, uid, runs, **paging):
        """Link only the same execution, including its shipped copy, to a logged score page."""
        # Readers must release the ledger before touching SQLite. A writer can already
        # hold the journal lock when publishing its next checkpoint.
        page, batches, configuration = self.ledger.rounds(uid, evidence=True, **paging)
        if not batches:
            return page
        for run in runs:
            if run.get("unavailable") or run["done"] < batches[-1]["through"]:
                continue
            key = original = run["id"]
            if run["source"] == "reference":
                original = key.removeprefix("ref-")
                if run["kind"] != "suite":
                    original = "official-" + original
            if execution_id({**run, "id": original}) != uid or digest(run["config"]) != configuration:
                continue
            # Equal scores and a short choice prefix are insufficient. Check every
            # original record fingerprint in each batch touching this page.
            try:
                for batch in batches:
                    with self._lock:
                        rows, _, _, source = _batch(self.db, key, batch["first"], batch["through"])
                    if source != batch["source_digest"] or rows != batch["rows"]:
                        break
                else:
                    page["replay"] = key
                    return page
            except (sqlite3.Error, LookupError, ValueError, TypeError):
                # A stale or damaged local copy must not hide the preserved scores.
                continue
        return page

    def create(self, key, *args, **kwargs):
        super().create(key, *args, **kwargs)
        self._publish(key)

    def state(self, key, *args, **kwargs):
        super().state(key, *args, **kwargs)
        self._publish(key)

    def seal(self, key, event):
        super().seal(key, event)
        self._publish(key)

    def add(self, key, *args, **kwargs):
        view = super().add(key, *args, **kwargs)
        n = view["position"]
        if n <= 5 or n % 50 == 0 or time.monotonic() - self._checkpoint >= 2:
            self._publish(key)
        return view

    def finish(self, key, *args, **kwargs):
        super().finish(key, *args, **kwargs)
        self._publish(key)

    def close(self):
        try:
            self._publish()
        finally:
            super().close()
