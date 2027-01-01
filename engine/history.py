"""Durable local experiment journal. A record and its counters commit together."""

from __future__ import annotations

import base64
import datetime
import hashlib
import json
import sqlite3
import struct
import threading
import zlib
from functools import lru_cache
from pathlib import Path
from typing import NamedTuple

from creator.policy import distance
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

# Format 2 is only for long practice suites. Keep the rows independently
# readable, including the full decision ID and the original record digest.
PACK_AT = 1_000
MAX_PAIRS = 500_000
_TAG = b"JH2"
_HEADER = struct.Struct("<3sI10sBBbBB3s3sBBBqQB32s32sdd")
_CHECKSUM = struct.Struct("<I")
_SIZE = _HEADER.size + _CHECKSUM.size
_TEXT_SIZE = 4 * ((_SIZE + 2) // 3)
_READERS = ("sports_fan", "entertainment_fan", "current_affairs_fan")


class _Fields(NamedTuple):
    """In the on-disk order of _HEADER. The first fields feed the SQLite index."""

    tag: bytes
    position: int
    day: bytes
    turn: int
    band: int
    change: int
    plays: int
    attempts: int
    scores: bytes
    control: bytes
    stops: int
    early: int
    skipped: int
    layout: int
    seed: int
    changed: int
    choice: bytes
    record: bytes
    mean: float
    delta: float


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


def reference_chunks(data):
    """Yield canonical JSON without a second giant copy of the entire index."""
    if data.get("format") != 2:
        yield canonical(data)
        return
    yield b"{"
    for index, key in enumerate(sorted(data)):
        if index:
            yield b","
        yield canonical(key) + b":"
        if key != "items":
            yield canonical(data[key])
            continue
        items = data[key]
        yield b"["
        for start in range(0, len(items), 1024):
            if start:
                yield b","
            yield canonical(items[start : start + 1024])[1:-1]
        yield b"]"
    yield b"}"


def reference_digest(data):
    content = hashlib.sha256()
    for part in reference_chunks({k: v for k, v in data.items() if k != "digest"}):
        content.update(part)
    return content.hexdigest()


def pack_header(view):
    """Encode a suite header once at publication. SQLite stores the same bytes."""
    try:
        delta = view["delta"]
        fields = _HEADER.pack(
            _TAG,
            view["position"],
            view["date"].encode("ascii"),
            view["round"],
            view["in_band"],
            (delta > 0) - (delta < 0),
            view["plays"],
            view["attempts"],
            bytes(view["scores"][who] for who in _READERS),
            bytes(view["control_scores"][who] for who in _READERS),
            view["gave_up"],
            view["early_stops"],
            view["skipped"],
            view["layout_seed"],
            view["selection_seed"],
            view["changed"],
            bytes.fromhex(view["choice_id"]),
            bytes.fromhex(view["digest"]),
            view["distance"],
            delta,
        )
        raw = fields + _CHECKSUM.pack(zlib.crc32(fields))
        # Reject truncation, unknown fields and incompatible future headers.
        if canonical(_read_header(raw)) != canonical(view):
            raise ValueError("Reference header cannot round-trip")
        return base64.b64encode(raw).decode("ascii")
    except (AttributeError, KeyError, OverflowError, TypeError, struct.error) as exc:
        raise ValueError("Invalid practice header") from exc


@lru_cache(maxsize=729)
def _score(values):
    if max(values) > 8:
        raise ValueError("Invalid reference scores")
    return sum(map(distance, values)), sum(n in (5, 6) for n in values)


def _intact(raw):
    return (
        len(raw) == _SIZE
        and raw.startswith(_TAG)
        and zlib.crc32(raw[: _HEADER.size]) == _CHECKSUM.unpack_from(raw, _HEADER.size)[0]
    )


def _checked_fields(raw):
    if not _intact(raw):
        raise ValueError("Corrupt reference header checksum")
    row = _Fields._make(_HEADER.unpack_from(raw))
    total, hits = _score(row.scores)
    diff = total - _score(row.control)[0]
    reached = 24 - row.skipped
    if (
        not 1 <= row.position <= MAX_PAIRS
        or row.turn != (row.position - 1) % 5 + 1
        or row.band != hits
        or row.mean != total / 3
        or row.delta != diff / 3
        or row.change != (diff > 0) - (diff < 0)
        or row.changed > 1
        or (row.turn == 1 and row.changed)
        or (not row.changed and row.control != row.scores)
        or row.plays != 3 * (1 + row.changed)
        or not row.early <= row.stops <= 3
        or not row.early <= row.skipped <= 8 * row.early
        or not sum(row.scores) <= reached <= row.attempts <= 8 * row.plays - row.skipped
        or row.attempts < reached + row.changed * sum(row.control)
        or row.seed >= 2**52
    ):
        raise ValueError("Inconsistent reference header")
    return row


def _read_header(raw):
    if not raw.startswith(_TAG):
        try:
            return _unpack(raw)
        except zlib.error as exc:
            raise ValueError("Corrupt stored header") from exc
    row = _checked_fields(raw)
    return {
        "position": row.position,
        "trial": (row.position - 1) // 5 + 1,
        "round": row.turn,
        "date": row.day.decode("ascii"),
        "scores": dict(zip(_READERS, row.scores, strict=True)),
        "control_scores": dict(zip(_READERS, row.control, strict=True)),
        "in_band": row.band,
        "distance": row.mean,
        "gave_up": row.stops,
        "early_stops": row.early,
        "skipped": row.skipped,
        "layout_seed": row.layout,
        "selection_seed": row.seed,
        "attempts": row.attempts,
        "plays": row.plays,
        "delta": row.delta,
        "changed": bool(row.changed),
        "choice_id": row.choice.hex(),
        "digest": row.record.hex(),
    }


def _packed_rows(bundle):
    meta = bundle["meta"]
    key, days = meta["id"], meta["config"]["days"]
    plays = attempts = 0
    for i, text in enumerate(bundle["items"], 1):
        if not isinstance(text, str) or len(text) != _TEXT_SIZE:
            raise ValueError("Invalid packed header size")
        raw = base64.b64decode(text, validate=True)
        row = _checked_fields(raw)
        scheduled = days[(i - 1) % len(days)]
        if row.position != i or row.day.decode("ascii") != scheduled:
            raise ValueError("Unexpected practice position or day")
        plays += row.plays
        attempts += row.attempts
        yield key, i, scheduled, row.turn, row.band, row.change, raw, None
    if plays != meta["plays"] or attempts != meta["attempts"]:
        raise ValueError("Inconsistent reference counters")


def check_reference(bundle, *, rows=False):
    """Check the portable envelope before allocating rows or changing a journal."""
    try:
        meta, items, fmt = bundle["meta"], bundle["items"], bundle["format"]
        total = meta["total"]
        if (
            type(fmt) is not int
            or fmt not in (1, 2)
            or not meta["id"].startswith("ref-")
            or type(total) is not int
            or not isinstance(items, list)
            or not 1 <= total <= MAX_PAIRS
            or len(items) != total
            or bundle["digest"] != reference_digest(bundle)
        ):
            raise ValueError("Invalid reference run")
        if fmt == 1:
            if any(row["position"] != n for n, row in enumerate(items, 1)):
                raise ValueError("Invalid reference index")
            return
        cfg = meta["config"]
        if (
            set(bundle) != {"format", "meta", "items", "report", "digest"}
            or bundle["report"] is not None
            or meta["kind"] != "suite"
            or cfg["kind"] != "suite"
            or meta["status"] != "completed"
            or meta["done"] != total
            or type(meta["plays"]) is not int
            or type(meta["attempts"]) is not int
            or not 3 * total <= meta["plays"] <= 6 * total
            or not meta["plays"] <= meta["attempts"] <= 8 * meta["plays"]
            or type(cfg["trials"]) is not int
            or cfg["trials"] * 5 != total
            or not isinstance(cfg["days"], list)
            or not cfg["days"]
            or any(len(block) != 5 for block in cfg["blocks"])
            or cfg["days"] != [day for block in cfg["blocks"] for day in block]
        ):
            raise ValueError("Invalid packed practice metadata")
        if rows:
            for _ in _packed_rows(bundle):
                pass
    except (TypeError, AttributeError, KeyError, OverflowError) as exc:
        raise ValueError("Malformed reference index") from exc


def reference_headers(bundle):
    """Iterate ordinary header dictionaries from either published format."""
    check_reference(bundle)
    if bundle["format"] == 1:
        yield from bundle["items"]
    else:
        for item in _packed_rows(bundle):
            yield _read_header(item[6])


class History:
    """One process owns the journal. Concurrent HTTP readers never observe half a pair."""

    def __init__(self, path: Path | str):
        fresh = str(path) == ":memory:" or not Path(path).exists()
        if str(path) != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self.db = sqlite3.connect(path, timeout=10, check_same_thread=False)
        try:
            self._initialize(fresh)
        except BaseException:
            # sqlite3's transaction context rolls back but leaves the connection
            # open. Release the file even if startup fails before History returns.
            self.db.close()
            raise

    def _initialize(self, fresh: bool):
        self.db.row_factory = sqlite3.Row
        with self.db:
            # WITHOUT ROWID tables spill records over roughly 1/4 page to a
            # dedicated overflow page. Keep normal suite pairs in one leaf.
            if fresh:
                self.db.execute("PRAGMA page_size=16384")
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
        return {"total": total, "offset": offset, "items": [_read_header(r[0]) for r in rows]}

    def one(self, key, position):
        with self._lock:
            result = self.db.execute(
                "SELECT header,payload FROM items WHERE run_id=? AND position=?", (key, position)
            ).fetchone()
        if not result:
            raise LookupError("That round has not finished")
        view, row = _read_header(result["header"]), _unpack(result["payload"])
        if view["position"] != position or (row is not None and header(row) != view):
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
                view = _read_header(row["header"])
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
            row = self.db.execute(
                "SELECT digest,kind,done FROM assets JOIN runs ON id=run_id WHERE id=?",
                (key,),
            ).fetchone()
            if not row:
                return None
            # A damaged cache can be rebuilt from its published archive at
            # startup. Never touch a user's local runs during that recovery.
            count = 0
            for (raw,) in self.db.execute("SELECT header FROM items WHERE run_id=?", (key,)):
                count += 1
                if (
                    row["kind"] == "suite"
                    and (len(raw) == _SIZE or raw.startswith(_TAG))
                    and not _intact(raw)
                ):
                    return None
            return row["digest"] if count == row["done"] else None

    def install(self, bundle: dict):
        """Register a portable, read-only reference without any background work."""
        check_reference(bundle)
        meta = bundle["meta"]
        key = meta["id"]
        report = bundle["report"]
        headers = bundle["items"]
        if bundle["format"] == 2:
            # This iterator checks the counters at exhaustion. Any failed check
            # rolls back the whole replacement, including the original asset.
            rows = _packed_rows(bundle)
            plays, attempts = meta["plays"], meta["attempts"]
        else:
            rows = (
                _item(key, h, report["rounds"][i] if report else None) for i, h in enumerate(headers)
            )
            plays = sum(h["plays"] for h in headers)
            attempts = sum(h["attempts"] for h in headers)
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
                    plays,
                    attempts,
                    _pack(meta["manifests"]),
                    _pack(meta["summary"]),
                    _pack(report),
                ),
            )
            self.db.executemany("INSERT INTO items VALUES(?,?,?,?,?,?,?,?)", rows)
            self.db.execute("INSERT INTO assets VALUES(?,?)", (key, bundle["digest"]))
