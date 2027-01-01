"""Append committed experiment results to the shared benchmark history."""

from __future__ import annotations

import hashlib
import json
import logging
import sqlite3
import time
from contextlib import closing
from pathlib import Path

from news.edition import digest

from .history import History, _read_header, _unpack
from .ledger import ORDER, ConcurrentUpdate, Ledger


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


def _sync(ledger, db, key, origin):
    """Take a high-water mark and only read those already committed result rows."""
    meta = db.execute(
        "SELECT id,kind,config,identity,status,created,updated,elapsed,total,done,"
        "plays,attempts,summary FROM runs WHERE source='local' AND id=?",
        (key,),
    ).fetchone()
    if meta is None:
        return 0
    uid = execution_id(meta)
    cursor = ledger.cursor(uid)
    done = meta["done"]
    through = cursor.get("through", 0)
    if through > done:
        # A stale copy of a journal must never roll back a more recent checkpoint.
        return 0
    if cursor and (
        cursor["total"] != meta["total"] or (cursor.get("status") == "completed" and through != done)
    ):
        raise ValueError("Incompatible benchmark journal")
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
                    "config": json.loads(meta["config"]),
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
    plays, attempts = cursor.get("plays", 0), cursor.get("attempts", 0)
    while through < done:
        first, last = through + 1, min(done, through + 500)
        rows, played, tried, source = _batch(db, key, first, last)
        plays += played
        attempts += tried
        events.append(
            (
                f"{uid}:from:{first}",
                "rounds",
                {
                    "run": uid,
                    "first": first,
                    "through": last,
                    "plays": plays,
                    "attempts": attempts,
                    "rows": rows,
                    "source_digest": source,
                },
            )
        )
        through = last
    if (plays, attempts) != (meta["plays"], meta["attempts"]):
        raise ValueError("Benchmark counts disagree with the journal")
    if cursor.get("status") != meta["status"] and (
        not cursor or cursor.get("updated", "") <= meta["updated"]
    ):
        data = {
            "run": uid,
            "through": done,
            "status": meta["status"],
            "plays": plays,
            "attempts": attempts,
            "updated": meta["updated"],
            "elapsed": meta["elapsed"],
        }
        if meta["status"] == "completed":
            data["summary"] = _unpack(meta["summary"])
        events.append((f"{uid}:state:{digest(data)[:24]}", "state", data))
    return ledger.add_many(events, expected=(uid, cursor)) if events else 0


def sync_job(ledger: Ledger, db, key: str, origin: str) -> int:
    for _ in range(3):
        try:
            return _sync(ledger, db, key, origin)
        except ConcurrentUpdate:
            continue
    raise ConcurrentUpdate("The worker is already publishing this execution")


def sync_all(ledger, db, origin):
    keys = db.execute("SELECT id FROM runs WHERE source='local' ORDER BY created,id").fetchall()
    return sum(sync_job(ledger, db, row[0], origin) for row in keys)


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
        super().__init__(path)
        self._publish()

    def _publish(self, key=None):
        with self._lock:
            try:
                if key is None or self.recording_error:
                    sync_all(self.ledger, self.db, self.origin)
                else:
                    sync_job(self.ledger, self.db, key, self.origin)
            except Exception as exc:
                # Do not turn an already committed run into a failed run or lose the
                # original result. Retry from SQLite at the next checkpoint / launch.
                if not self.recording_error:
                    logging.warning("Benchmark log update deferred. Results are in SQLite. %s", exc)
                self.recording_error = "Benchmark log update pending. The journal retains all results."
            else:
                self.recording_error = None
            self._checkpoint = time.monotonic()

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
