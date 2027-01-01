"""Single-file append-only JSON history with an OS lock and recoverable tail writes."""

from __future__ import annotations

import errno
import hashlib
import json
import os
import threading
from collections.abc import Iterable
from contextlib import contextmanager
from copy import deepcopy
from datetime import UTC, datetime
from pathlib import Path

from .benchmark_index import Catalogue

_SHIPPED = Path(__file__).resolve().parents[1] / "benchmarks.json"
DEFAULT = _SHIPPED
COLUMNS = (
    "trial",
    "round",
    "date",
    "learning",
    "fixed",
    "changed",
    "plays",
    "attempts",
    "gave_up",
    "stopped_early",
    "skipped",
    "layout_seed",
    "choice_prefix",
)
ORDER = ("sports_fan", "entertainment_fan", "current_affairs_fan")
_LOCK = threading.RLock()
_START = "0" * 64
_END = b"\n]}\n"


def _encode(value) -> bytes:
    return json.dumps(
        value, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False
    ).encode("utf8")


_PREFIX = (
    b'{"format":"john-crossword/benchmarks-v1",\n"readers":'
    + _encode(ORDER)
    + b',\n"round_columns":'
    + _encode(COLUMNS)
    + b',\n"events":[\n'
)


def _sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def _verified_signature(row, payload):
    """Check the exact v1 bytes, chain hash and retry key with one encoding of the scores."""
    # In v1, "data" sorts first. Share its canonical encoding across the two
    # objects and the [event, data] tuple, without searching inside user text.
    header = row.copy()
    data = _encode(header.pop("data", None))
    if header.keys() != {"digest", "event", "key", "previous", "recorded_at", "sequence"}:
        raise ValueError("Invalid benchmark event fields")
    prefix = b'{"data":' + data + b","
    if prefix + _encode(header)[1:] != payload:
        raise ValueError("Unexpected benchmark encoding")
    expected = header.pop("digest")
    if _sha(prefix + _encode(header)[1:]) != expected:
        raise ValueError("Benchmark sequence or checksum mismatch")
    return _sha(b"[" + _encode(header["event"]) + b"," + data + b"]")


def _write_sidecar(path: Path, data: bytes):
    temp = path.with_name(path.name + ".tmp")
    with temp.open("wb") as file:
        file.write(data)
        file.flush()
        os.fsync(file.fileno())
    # Only a disposable recovery record is replaced. Never replace the ledger.
    temp.replace(path)


@contextmanager
def _owner(path):
    with _LOCK, path.open("a+b") as handle:
        if not handle.tell():
            handle.write(b"0")
            handle.flush()
        handle.seek(0)
        if os.name == "nt":
            import msvcrt

            # LK_LOCK can time out after about ten seconds even when another
            # process is making progress auditing a large journal. Retry the
            # lock only, before reading or appending any event.
            for attempt in range(12):
                try:
                    msvcrt.locking(handle.fileno(), msvcrt.LK_LOCK, 1)
                    break
                except OSError as exc:
                    if exc.errno != errno.EDEADLK or attempt == 11:
                        raise
        else:
            import fcntl

            fcntl.flock(handle.fileno(), fcntl.LOCK_EX)
        # Closing the file releases the OS lock on a normal or abrupt exit.
        yield


class Ledger:
    """Append new events, treating an exact retry as a no-op and a conflict as an error."""

    def __init__(self, path: Path | None = None):
        self.path = Path(path or DEFAULT).resolve()
        self.lock = self.path.with_name("." + self.path.name + ".lock")
        self.pending = self.lock.with_suffix(".pending")
        self.tip = self.lock.with_suffix(".tip")
        self._reset()

    def _reset(self):
        self._keys = {}
        self._head = _START
        self._runs = {}
        self._records = []
        self._catalogue = Catalogue()
        self._length = len(_PREFIX)
        self._content = hashlib.sha256(_PREFIX)
        self._stat = None

    def _marker(self):
        st = self.path.stat()
        return st.st_ino, st.st_size, st.st_mtime_ns

    def _remember(self, item, payload, signature):
        key, event, data = item["key"], item["event"], item["data"]
        if not isinstance(data, dict) or not isinstance(key, str) or not key:
            raise ValueError("Invalid benchmark event")
        if not isinstance(event, str) or not event or key in self._keys:
            raise ValueError("Invalid or duplicate benchmark key")
        self._keys[key] = signature
        self._head = item["digest"]
        if self._records:
            self._length += 2  # comma and LF
            self._content.update(b",\n")
        self._content.update(payload)
        self._records.append((self._length, len(payload)))
        self._length += len(payload)
        self._catalogue.remember(item)
        if event in {"run", "rounds", "state"}:
            cursor = self._runs.setdefault(data["run"], {})
            if event == "run" and "config" in data:
                cursor["configuration"] = _sha(_encode(data["config"]))
            for field in ("status", "through", "plays", "attempts", "updated", "elapsed", "total"):
                if field in data:
                    cursor[field] = data[field]

    def _consume_prefix(self, file):
        """A separate writer extended the file. Verify old bytes before parsing the suffix."""
        count = self._length
        prefix = hashlib.sha256()
        while count:
            block = file.read(min(count, 1024 * 1024))
            if not block:
                raise ValueError("Existing benchmark history has been shortened")
            prefix.update(block)
            count -= len(block)
        if prefix.digest() != self._content.digest() or file.read(2) != b",\n":
            raise ValueError("Prior benchmark bytes changed during append")

    def _scan(self, visitor=None, *, incremental=False):
        tip = json.loads(self.tip.read_bytes()) if self.tip.exists() else None
        with self.path.open("rb") as file:
            if incremental and self._keys and self._stat and self._marker()[1] > self._stat[1]:
                self._consume_prefix(file)
                self._stat = None
            else:
                self._reset()
                if file.read(len(_PREFIX)) != _PREFIX:
                    raise ValueError("Unrecognised benchmarks.json. No history was changed.")
            line = file.readline()
            if self._keys and line == b"\n":
                raise ValueError("Unexpected trailing comma in benchmarks.json")
            while line != b"\n":
                if not line.endswith(b"\n"):
                    raise ValueError("Incomplete benchmark event")
                raw = line.removesuffix(b"\n")
                payload = raw.removesuffix(b",")
                row = json.loads(payload)
                if not isinstance(row, dict):
                    raise ValueError("Invalid benchmark event")
                if row.get("sequence") != len(self._keys) + 1 or row.get("previous") != self._head:
                    raise ValueError("Benchmark sequence or checksum mismatch")
                self._remember(row, payload, _verified_signature(row, payload))
                if tip and row["sequence"] == tip["sequence"] and row["digest"] != tip["digest"]:
                    raise ValueError("Existing benchmark history has diverged")
                if visitor is not None:
                    visitor(row)
                if not raw.endswith(b","):
                    break
                line = file.readline()
                if line == b"\n":
                    raise ValueError("Unexpected trailing comma in benchmarks.json")
            if file.read() != _END[1:]:
                raise ValueError("Missing end of benchmarks.json")
        if tip and tip["sequence"] > len(self._keys):
            raise ValueError("Existing benchmark history has been shortened")
        if self._keys and (not tip or tip["sequence"] < len(self._keys)):
            self._save_tip()
        self._stat = self._marker()

    def _save_tip(self):
        _write_sidecar(self.tip, _encode({"sequence": len(self._keys), "digest": self._head}))

    def _restore(self):
        if not self.pending.exists():
            return
        # Only complete a previously prepared append. Never discard an unfamiliar tail.
        metadata, data = self.pending.read_bytes().split(b"\n", 1)
        tag = json.loads(metadata)
        offset = tag["offset"]
        if not data.endswith(_END) or _sha(data) != tag["content"] or offset < len(_PREFIX):
            raise ValueError("Invalid benchmark recovery record")
        with self.path.open("r+b") as file:
            file.seek(max(0, offset - 2048))
            if _sha(file.read(min(offset, 2048))) != tag["anchor"]:
                raise ValueError("Benchmark recovery anchor mismatch")
            tail = file.read()
            if not data.startswith(tail) and not any(
                tail == data[:k] + _END[k:] for k in range(len(_END))
            ):
                raise ValueError("Refusing to replace an unknown benchmark tail")
            if tail != data:
                self._write_tail(file, offset, data)
        self._scan()
        self._save_tip()
        self.pending.unlink()

    @staticmethod
    def _write_tail(file, offset, data):
        # The cursor is on the old closing punctuation. Every old event byte stays in place.
        file.seek(offset)
        file.write(data)
        file.flush()
        os.fsync(file.fileno())

    @contextmanager
    def _locked(self, *, force=False, visitor=None):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with _owner(self.lock):
            self._restore()
            if not self.path.exists():
                if self.path == _SHIPPED or self.tip.exists() or self._stat is not None:
                    raise ValueError("Missing prior benchmarks.json. Restore it before continuing.")
                with self.path.open("xb") as file:
                    file.write(_PREFIX + _END)
                    file.flush()
                    os.fsync(file.fileno())
            if force or self._stat != self._marker():
                self._scan(visitor, incremental=not force)
            yield

    def check(self, visitor=None):
        """Verify the complete chain, optionally streaming each original record to a consumer."""
        with self._locked(force=True, visitor=visitor):
            return {"events": len(self._keys), "runs": len(self._runs), "digest": self._head}

    def cursor(self, run_id):
        with self._locked():
            return dict(self._runs.get(run_id, {}))

    def run_prefix(self, uid, expected):
        """Snapshot immutable batch fingerprints before comparing a journal outside the lock."""
        with self._locked():
            if expected != self._runs.get(uid):
                raise ConcurrentUpdate("Benchmark advanced during prefix verification")
            first = 1
            batches = []
            for through, _ in self._catalogue.batches.get(uid, ()):
                batches.append((through, self._keys[f"{uid}:from:{first}"]))
                first = through + 1
            if first != expected["through"] + 1:
                raise ValueError("Incomplete benchmark prefix")
            summary = None
            if expected.get("status") == "completed":
                seq = self._catalogue.items[uid]["state"]
                start, size = self._records[seq - 1]
                with self.path.open("rb") as file:
                    file.seek(start)
                    summary = json.loads(file.read(size))["data"]["summary"]
            return batches, summary

    def snapshot(self):
        """Return a consistent, bounded stream, even if a worker appends mid-download."""
        with self._locked():
            length = self._length
        return self._chunks(length)

    def prefix_snapshots(self, sizes, through):
        """Map historical file sizes to complete event counts and bounded byte streams."""
        wanted = set(sizes)
        with self._locked():
            if not 0 <= through <= len(self._records):
                raise ValueError("Invalid benchmark checkpoint")
            offsets = {len(_PREFIX) + len(_END): 0}
            for n, (start, length) in enumerate(self._records, 1):
                if n > through:
                    break
                size = start + length + len(_END)
                if size in wanted:
                    offsets[size] = n
        if wanted - offsets.keys():
            raise ValueError("A previous benchmarks.json does not end at a retained event")
        return {size: (offsets[size], self._chunks(size - len(_END))) for size in wanted}

    def _chunks(self, length):
        with self.path.open("rb") as file:
            while length:
                piece = file.read(min(length, 64 * 1024))
                if not piece:
                    raise ValueError("Benchmark file shortened while reading")
                length -= len(piece)
                yield piece
        yield _END

    def inspect(self, start=1, limit=1):
        """Read a page of events using their verified byte offsets."""
        with self._locked():
            if start <= 0 or not 1 <= limit <= 100:
                raise ValueError("Invalid benchmark page")
            records = self._records[start - 1 : start - 1 + limit]
            result = []
            with self.path.open("rb") as file:
                for offset, size in records:
                    file.seek(offset)
                    result.append(json.loads(file.read(size)))
            return result

    def overview(self):
        with self._locked():
            return {
                "events": len(self._keys),
                "digest": self._head,
                "bytes": self._length + len(_END),
                **deepcopy(self._catalogue.overview()),
            }

    def timeline(self, first: int):
        """Events from one execution, even when several writers interleaved appends."""
        with self._locked():
            points = self._catalogue.timelines.get(first)
            if not points:
                raise LookupError("Unknown benchmark timeline")
            return {"first": first, "latest": points[-1]["sequence"], "items": deepcopy(points)}

    def rounds(self, key, *, offset=0, limit=10, evidence=False):
        """Optionally return the complete batches for a page to check after releasing the lock."""
        with self._locked(), self.path.open("rb") as file:
            batches = []

            def read(seq):
                start, size = self._records[seq - 1]
                file.seek(start)
                row = json.loads(file.read(size))
                if evidence:
                    batches.append(row["data"])
                return row

            page = self._catalogue.page(key, offset, limit, read)
            if evidence:
                return page, batches, self._runs[key]["configuration"]
            return page

    def add(self, key: str, event: str, data: dict) -> bool:
        return self.add_many([(key, event, data)]) == 1

    def add_many(self, events: Iterable[tuple[str, str, dict]], *, expected=None) -> int:
        """Commit an ordered batch in one append, or leave the original bytes untouched."""
        with self._locked():
            if expected is not None:
                uid, cursor = expected
                if cursor != self._runs.get(uid, {}):
                    raise ConcurrentUpdate("Benchmark advanced during synchronization")
            items, new = [], {}
            previous = self._head
            for key, event, data in events:
                if not isinstance(key, str) or not key or not isinstance(event, str) or not event:
                    raise ValueError("A benchmark needs a unique key and event type")
                if not isinstance(data, dict) or (
                    event in {"run", "rounds", "state"} and not isinstance(data.get("run"), str)
                ):
                    raise ValueError("Invalid benchmark payload")
                # JSON object keys are always strings. Establish the persisted form
                # before computing a digest, also isolating mutable caller objects.
                encoded = _encode(data)
                data = json.loads(encoded)
                if _encode(data) != encoded:
                    raise ValueError("Use unambiguous string keys for benchmark objects")
                signature = _sha(_encode([event, data]))
                known = new.get(key, self._keys.get(key))
                if known is not None:
                    if known != signature:
                        raise ValueError(f"Benchmark key {key!r} is already bound to a different result")
                    continue
                row = {
                    "sequence": len(self._keys) + len(items) + 1,
                    "recorded_at": datetime.now(UTC).isoformat(timespec="milliseconds"),
                    "previous": previous,
                    "key": key,
                    "event": event,
                    "data": data,
                }
                previous = row["digest"] = _sha(_encode(row))
                items.append(row)
                new[key] = signature
            if not items:
                return 0
            payloads = list(map(_encode, items))
            extra = (b",\n" if self._keys else b"") + b",\n".join(payloads) + _END
            with self.path.open("r+b") as file:
                offset = file.seek(-len(_END), os.SEEK_END)
                if file.read() != _END:
                    raise ValueError("Refusing to append to an incomplete benchmark history")
                file.seek(max(0, offset - 2048))
                tag = {
                    "offset": offset,
                    "anchor": _sha(file.read(min(offset, 2048))),
                    "content": _sha(extra),
                }
                _write_sidecar(self.pending, _encode(tag) + b"\n" + extra)
                self._write_tail(file, offset, extra)
            for item, payload in zip(items, payloads, strict=True):
                self._remember(item, payload, new[item["key"]])
            self._stat = self._marker()
            self._save_tip()
            self.pending.unlink()
            return len(items)


class ConcurrentUpdate(RuntimeError):
    """A second process published results for the same execution."""
