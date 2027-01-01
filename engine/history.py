"""Durable local experiment journal. A record and its counters commit together."""

from __future__ import annotations

import datetime
import json
import sqlite3
import threading
import zlib
from pathlib import Path

from news.acquire import canonical
from news.edition import digest
from solver.referee import PERSONAS

STATUS = frozenset(
    {
        "preparing",
        "running",
        "pausing",
        "paused",
        "stopping",
        "cancelled",
        "interrupted",
        "completed",
        "failed",
    }
)
ACTIVE = ("preparing", "running", "pausing", "paused", "stopping")
SCHEMA = """
CREATE TABLE IF NOT EXISTS runs(
 id TEXT PRIMARY KEY, source TEXT NOT NULL, kind TEXT NOT NULL,
 config TEXT NOT NULL, identity TEXT NOT NULL, status TEXT NOT NULL,
 created TEXT NOT NULL, updated TEXT NOT NULL, elapsed REAL NOT NULL DEFAULT 0,
 total INTEGER NOT NULL, done INTEGER NOT NULL DEFAULT 0,
 plays INTEGER NOT NULL DEFAULT 0, attempts INTEGER NOT NULL DEFAULT 0,
 error TEXT, manifests BLOB, summary BLOB, report BLOB
);
CREATE TABLE IF NOT EXISTS items(
 run_id TEXT NOT NULL REFERENCES runs(id) ON DELETE CASCADE,
 position INTEGER NOT NULL, day TEXT NOT NULL, turn INTEGER NOT NULL,
 solved INTEGER NOT NULL, change INTEGER, header BLOB NOT NULL, payload BLOB,
 PRIMARY KEY(run_id,position)
) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS seals(
 run_id TEXT NOT NULL REFERENCES runs(id) ON DELETE CASCADE,
 puzzle TEXT NOT NULL, decision BLOB NOT NULL, result BLOB,
 PRIMARY KEY(run_id,puzzle)
) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS assets(
 run_id TEXT PRIMARY KEY REFERENCES runs(id) ON DELETE CASCADE, digest TEXT NOT NULL
);
"""
_METADATA = (
    "id,source,kind,config,identity,status,created,updated,elapsed,total,done,plays,attempts,error"
)


def utc():
    return datetime.datetime.now(datetime.UTC).isoformat(timespec="milliseconds")


def _pack(data):
    if data is None:
        return None
    return zlib.compress(canonical(data), 3)


def _unpack(data):
    return json.loads(zlib.decompress(data)) if data is not None else None


def _record(row):
    if row is None:
        raise LookupError("Run not found")
    result = dict(row)
    result["config"] = json.loads(result["config"])
    for field in ("manifests", "summary", "report"):
        if field in result:
            result[field] = _unpack(result[field])
    return result


def header(row: dict) -> dict:
    """Small searchable index, complete content digest for exact reconstruction."""
    if "adaptive" in row:
        adaptive = row["adaptive"]
        control = row["control"]
        trial = row["index"] + 1
        position = (trial - 1) * 5 + row["round"]
        played = row["actual_plays"]
        changed = row["changed"]
        choice_id = row["choice_id"]
    else:
        adaptive = row["metrics"]
        other = row.get("control")
        control = other["metrics"] if other else None
        trial = 1
        position = row["round"]
        played = len(PERSONAS) * (2 if other else 1)
        choice_id = row["choice"]["id"]
        changed = choice_id != other["choice"]["id"] if other else None
    diff = None
    if control:
        diff = sum(adaptive["distances"].values()) - sum(control["distances"].values())
    return {
        "position": position,
        "trial": trial,
        "round": row["round"],
        "date": row["date"],
        "scores": adaptive["solved"],
        "in_band": adaptive["in_band"],
        "distance": adaptive["mean_distance"],
        "gave_up": adaptive["gave_up"],
        "early_stops": adaptive["early_stops"],
        "skipped": adaptive["skipped"],
        "layout_seed": row["search"]["seed"] if "search" in row else None,
        "selection_seed": row["selection_seed"]
        if "adaptive" in row
        else row["choice"]["selection"]["seed"],
        "attempts": adaptive["attempts"] + (control["attempts"] if played == 6 else 0),
        "plays": played,
        "control_scores": control["solved"] if control else None,
        "delta": diff / len(PERSONAS) if diff is not None else None,
        "changed": changed,
        "choice_id": choice_id,
        "digest": digest(row),
    }


def _item(run_id, view, payload):
    difference = view["delta"]
    change = None if difference is None else (difference > 0) - (difference < 0)
    return (
        run_id,
        view["position"],
        view["date"],
        view["round"],
        view["in_band"],
        change,
        _pack(view),
        _pack(payload),
    )


class History:
    """One process owns the journal. Concurrent HTTP readers never observe half a pair."""

    def __init__(self, path: Path | str):
        if str(path) != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self.db = sqlite3.connect(path, timeout=10, check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        with self.db:
            self.db.execute("PRAGMA foreign_keys=ON")
            self.db.execute("PRAGMA journal_mode=WAL")
            self.db.execute("PRAGMA synchronous=FULL")
            self.db.executescript(SCHEMA)
            self.db.executemany(
                "UPDATE runs SET status='interrupted', updated=? WHERE source='local' AND status=?",
                [(utc(), state) for state in ACTIVE],
            )

    def close(self):
        with self._lock:
            self.db.close()

    def create(self, key, config, identity, total):
        now = utc()
        with self._lock, self.db:
            self.db.execute(
                "INSERT INTO runs(id,source,kind,config,identity,status,created,updated,total) "
                "VALUES(?,'local',?,?,?,'preparing',?,?,?)",
                (key, config["kind"], canonical(config).decode(), identity, now, now, total),
            )

    def _writable(self, key):
        row = self.db.execute(
            "SELECT status,done,total FROM runs WHERE id=? AND source='local'", (key,)
        ).fetchone()
        if not row or row["status"] == "completed":
            raise ValueError("This run is read-only")
        return row

    def state(self, key, status, *, elapsed, error=None, summary=None):
        if status not in STATUS - {"completed"}:
            raise ValueError("Invalid state")
        with self._lock, self.db:
            self._writable(key)
            self.db.execute(
                "UPDATE runs SET status=?,elapsed=?,error=?,updated=?,summary=COALESCE(?,summary) WHERE id=?",
                (status, elapsed, error, utc(), _pack(summary), key),
            )

    def manifest(self, key, manifests):
        with self._lock, self.db:
            self._writable(key)
            previous = self.db.execute("SELECT manifests FROM runs WHERE id=?", (key,)).fetchone()[0]
            if previous and _unpack(previous) != manifests:
                raise ValueError("Edition manifests changed since the run started")
            self.db.execute(
                "UPDATE runs SET manifests=?,updated=? WHERE id=?", (_pack(manifests), utc(), key)
            )

    def seal(self, key, event):
        """Check a repeated decision before replaying an interrupted formal session."""
        puzzle = event["puzzle_id"]
        with self._lock, self.db:
            self._writable(key)
            saved = self.db.execute(
                "SELECT decision,result FROM seals WHERE run_id=? AND puzzle=?", (key, puzzle)
            ).fetchone()
            if event["event"] == "sealed":
                if saved:
                    if _unpack(saved["decision"]) != event:
                        raise ValueError("A replayed decision differs from its saved seal")
                else:
                    self.db.execute("INSERT INTO seals VALUES(?,?,?,NULL)", (key, puzzle, _pack(event)))
            elif event["event"] == "completed":
                if not saved or (saved["result"] and _unpack(saved["result"]) != event):
                    raise ValueError("A completed puzzle requires its original sealed decision")
                self.db.execute(
                    "UPDATE seals SET result=? WHERE run_id=? AND puzzle=?", (_pack(event), key, puzzle)
                )
            else:
                raise ValueError("Only a decision or complete puzzle belongs in this journal")

    def staged(self, key):
        with self._lock:
            return [
                _unpack(r[0])
                for r in self.db.execute(
                    "SELECT result FROM seals WHERE run_id=? AND result IS NOT NULL ORDER BY puzzle",
                    (key,),
                )
            ]

    def add(self, key, row, elapsed, summary=None):
        view = header(row)
        with self._lock, self.db:
            job = self._writable(key)
            if view["position"] != job["done"] + 1 or view["position"] > job["total"]:
                raise ValueError("A journal cannot skip or repeat a round")
            self.db.execute("INSERT INTO items VALUES(?,?,?,?,?,?,?,?)", _item(key, view, row))
            self.db.execute(
                "UPDATE runs SET done=done+1,plays=plays+?,attempts=attempts+?,elapsed=?,"
                "updated=?,summary=COALESCE(?,summary) WHERE id=?",
                (view["plays"], view["attempts"], elapsed, utc(), _pack(summary), key),
            )
        return view

    def finish(self, key, *, elapsed, summary, report=None):
        with self._lock, self.db:
            job = self._writable(key)
            if job["done"] != job["total"]:
                raise ValueError("Cannot finish an incomplete run")
            self.db.execute(
                "UPDATE runs SET status='completed',summary=?,report=?,elapsed=?,updated=? WHERE id=?",
                (_pack(summary), _pack(report), elapsed, utc(), key),
            )

    def get(self, key, *, detail=False):
        columns = _METADATA + (",summary,manifests,report" if detail else "")
        with self._lock:
            return _record(
                self.db.execute("SELECT " + columns + " FROM runs WHERE id=?", (key,)).fetchone()
            )

    def runs(self):
        with self._lock:
            rows = self.db.execute(
                "SELECT " + _METADATA + " FROM runs ORDER BY created DESC,id DESC"
            ).fetchall()
            return [_record(r) for r in rows]

    def page(self, key, *, offset=0, limit=25, day=None, turn=None, outcome="all"):
        if not (0 <= offset <= 1_000_000 and 1 <= limit <= 100):
            raise ValueError("Invalid round page")
        masks = {
            "all": "1",
            "better": "change=-1",
            "same": "change=0",
            "worse": "change=1",
            "target": "solved=3",
            "outside": "solved<3",
        }
        if outcome not in masks:
            raise ValueError("Unknown comparison filter")
        where = "run_id=? AND " + masks[outcome]
        params = [key]
        if day:
            where += " AND day=?"
            params.append(day)
        if turn is not None:
            where += " AND turn=?"
            params.append(turn)
        with self._lock:
            total = self.db.execute("SELECT COUNT(*) FROM items WHERE " + where, params).fetchone()[0]
            rows = self.db.execute(
                "SELECT header FROM items WHERE " + where + " ORDER BY position LIMIT ? OFFSET ?",
                (*params, limit, offset),
            ).fetchall()
        return {"total": total, "offset": offset, "items": [_unpack(r[0]) for r in rows]}

    def one(self, key, position):
        with self._lock:
            result = self.db.execute(
                "SELECT header,payload FROM items WHERE run_id=? AND position=?", (key, position)
            ).fetchone()
        if not result:
            raise LookupError("That round has not finished")
        view, row = map(_unpack, result)
        if row is not None and header(row) != view:
            raise ValueError("Saved run data changed")
        return view, row

    def stream(self, key, *, headers=False):
        """Bounded reads leave the worker free to append during a large export."""
        end = self.get(key)["done"]
        columns = "position,header" if headers else "position,header,payload"
        for start in range(1, end + 1, 128):
            stop = min(start + 127, end)
            with self._lock:
                batch = self.db.execute(
                    f"SELECT {columns} FROM items WHERE run_id=? AND position BETWEEN ? AND ? "
                    "ORDER BY position",
                    (key, start, stop),
                ).fetchall()
            if len(batch) != stop - start + 1:
                raise ValueError("Missing round in journal")
            for i, row in enumerate(batch, start):
                view = _unpack(row["header"])
                if i != row["position"] or view["position"] != i:
                    raise ValueError("Missing round in journal")
                if headers:
                    yield view
                else:
                    payload = _unpack(row["payload"])
                    if not payload or digest(payload) != view["digest"]:
                        raise ValueError("Saved record missing or changed")
                    yield payload

    def asset(self, key):
        with self._lock:
            row = self.db.execute("SELECT digest FROM assets WHERE run_id=?", (key,)).fetchone()
            return row[0] if row else None

    def install(self, bundle: dict):
        """Register a portable, read-only reference without any background work."""
        meta = bundle["meta"]
        key = meta["id"]
        if not key.startswith("ref-") or bundle["digest"] != digest(
            {k: v for k, v in bundle.items() if k != "digest"}
        ):
            raise ValueError("Invalid reference run")
        report = bundle["report"]
        headers = bundle["items"]
        if meta["total"] != len(headers) or any(
            row["position"] != n for n, row in enumerate(headers, 1)
        ):
            raise ValueError("Invalid reference index")
        with self._lock, self.db:
            old = self.db.execute("SELECT source,identity FROM runs WHERE id=?", (key,)).fetchone()
            if old:
                if old["source"] != "reference":
                    raise ValueError("Local and reference names must differ")
                if self.asset(key) == bundle["digest"]:
                    return
                self.db.execute("DELETE FROM runs WHERE id=? AND source='reference'", (key,))
            self.db.execute(
                "INSERT INTO runs(id,source,kind,config,identity,status,created,updated,elapsed,total,done,plays,"
                "attempts,manifests,summary,report) VALUES(?,'reference',?,?,?,'completed',?,?,?,?,?,?,?,?,?,?)",
                (
                    key,
                    meta["kind"],
                    canonical(meta["config"]).decode(),
                    meta["identity"],
                    meta["created"],
                    meta["updated"],
                    meta["elapsed"],
                    meta["total"],
                    meta["total"],
                    sum(h["plays"] for h in headers),
                    sum(h["attempts"] for h in headers),
                    _pack(meta["manifests"]),
                    _pack(meta["summary"]),
                    _pack(report),
                ),
            )
            self.db.executemany(
                "INSERT INTO items VALUES(?,?,?,?,?,?,?,?)",
                (_item(key, h, report["rounds"][i] if report else None) for i, h in enumerate(headers)),
            )
            self.db.execute("INSERT INTO assets VALUES(?,?)", (key, bundle["digest"]))
