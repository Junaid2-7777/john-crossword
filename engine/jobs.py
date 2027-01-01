"""One background worker, observable milestones, durable per-puzzle checkpoints."""

from __future__ import annotations

import contextlib
import copy
import gzip
import io
import json
import logging
import sqlite3
import threading
import time
import uuid
import zlib
from pathlib import Path

from creator.policy import initial_state
from news.acquire import canonical, save
from news.edition import digest

from . import followup, formal, history, suite
from .history import ACTIVE, History, header
from .library import BUDGETS, DEVELOPMENT, TRAINING, Library

MAX_TRIALS = history.MAX_PAIRS // 5
MAX_SEED = 2_147_483_647
# A full 500,000-pair format 2 index is under 86 MiB before compression.
_MAX_REFERENCE_BYTES = 96 * 1024**2


class Busy(RuntimeError):
    """Another local command is currently using the worker."""


class _Cancelled(Exception):
    pass


def _int(x, low, high, name):
    if type(x) is not int or not low <= x <= high:
        raise ValueError(f"{name} must be a whole number between {low:,} and {high:,}")
    return x


def configure(spec: dict, library: Library) -> dict:
    """Turn web or CLI options into a fully explicit, replayable request."""
    if not isinstance(spec, dict):
        raise ValueError("Choose a run type")
    kind = spec.get("kind", "suite")
    if kind == "training":
        if set(spec) - {"kind"} or not set(TRAINING) <= set(library.days):
            raise ValueError("Locked training requires all five training editions and fixed settings")
        return {
            "kind": kind,
            "days": list(TRAINING),
            "budget": "full",
            "seed": 0,
            "sample_size": None,
            "trials": 1,
        }
    base = {"kind", "budget", "seed", "sample_size"}
    if kind == "suite":
        allowed = base | {"block", "trials", "refresh"}
        block = spec.get("block", "all")
        if block == "all":
            blocks = library.blocks
        else:
            blocks = [b for b in library.blocks if b[0] == block]
        if not blocks:
            raise ValueError("Choose an available five-day practice block")
        extra = {
            "blocks": blocks,
            "block": block,
            "days": [d for b in blocks for d in b],
            "trials": _int(spec.get("trials", 1), 1, MAX_TRIALS, "Trials"),
            "refresh": _int(spec.get("refresh", suite.DEFAULT_REFRESH), 0, MAX_TRIALS, "Refresh"),
        }
    elif kind == "practice":
        allowed = base | {"day"}
        day = spec.get("day")
        if day not in DEVELOPMENT or day not in library.days:
            raise ValueError("Choose an available practice date")
        extra = {"days": [day], "trials": 1}
    else:
        raise ValueError("Unsupported run type")
    if set(spec) - allowed:
        raise ValueError("Unknown settings for this run type")
    budget = spec.get("budget", "full")
    if budget not in BUDGETS:
        raise ValueError("Unknown news budget")
    maximum = library.settings["layout_limit"]
    sample = _int(spec.get("sample_size", min(16, maximum)), 1, maximum, "Sample size")
    return {
        **extra,
        "kind": kind,
        "seed": _int(spec.get("seed", 0), 0, MAX_SEED, "Seed"),
        "budget": budget,
        "sample_size": sample,
    }


def count(config: dict):
    return config["trials"] * (1 if config["kind"] == "practice" else 5)


def resolve(library: Library, store: History, key: str, position: int) -> dict:
    """Return a complete replay, checking the archived choice and control."""
    run = store.get(key)
    view, row = store.one(key, position)
    if run["kind"] == "suite":
        config = run["config"]
        if library.identity(config["days"]) != run["identity"]:
            raise ValueError("The engine or editions changed. Open this run at its recorded revision.")
        trial = view["trial"] - 1
        idx = trial % len(config["blocks"])
        editions = [library.edition(d, config["budget"]) for d in config["blocks"][idx]]
        detail = suite.reconstruct(
            editions,
            offset=suite.search_offset(trial, len(config["blocks"]), config.get("refresh", 0)),
            trial=trial,
            block_index=idx,
            round_number=view["round"],
            seed=config["seed"],
            sample_size=config["sample_size"],
        )
        if header(detail["record"]) != view:
            raise ValueError("Reconstruction disagrees with the original trial")
        detail.update(
            date=view["date"],
            round=view["round"],
            comparison={
                k: v
                for k, v in detail["record"].items()
                if k
                in (
                    "changed",
                    "layout_changed",
                    "answers_added",
                    "answers_removed",
                    "clues_changed",
                    "mean_distance_delta",
                    "brier_delta",
                    "adaptive",
                    "control",
                )
            },
        )
    else:
        if row is None:
            raise LookupError("Missing saved puzzle")
        detail = row
    return {"header": view, **library.inspect(detail)}


def bundle(store: History, key: str, reference_id: str) -> dict:
    """A portable index. Large practice traces are reconstructed from the saved inputs."""
    meta = store.get(key, detail=True)
    if meta["status"] != "completed" or not reference_id.startswith("ref-"):
        raise ValueError("Only completed jobs can be packaged as references")
    report = meta.pop("report")
    meta.update(id=reference_id, source="reference")
    items = store.stream(key, headers=True)
    packed = meta["kind"] == "suite" and meta["total"] >= history.PACK_AT
    output = {
        "format": 2 if packed else 1,
        "meta": meta,
        "items": [history.pack_header(item) for item in items] if packed else list(items),
        "report": report,
    }
    output["digest"] = history.reference_digest(output)
    return output


def write_bundle(path: Path, data: dict):
    if data["format"] == 1:
        save(path, gzip.compress(canonical(data), compresslevel=9, mtime=0))
        return
    compressed = io.BytesIO()
    with gzip.GzipFile(fileobj=compressed, mode="wb", compresslevel=9, mtime=0) as target:
        for chunk in history.reference_chunks(data):
            target.write(chunk)
    save(path, compressed.getvalue())


def references(library: Library) -> dict:
    index = library.data / "results" / "index.json"
    if not index.is_file():
        return {}
    result = {}
    for ref in json.loads(index.read_bytes())["runs"]:
        name = ref["id"]
        if not name.startswith("ref-") or not name.replace("-", "").isalnum() or name in result:
            raise ValueError("Invalid or duplicate reference identifier")
        result[name] = ref
    return result


def read_bundle(library: Library, key: str) -> dict:
    index = references(library)
    if key not in index:
        raise LookupError(f"No published run named {key}")
    return _load_reference(library, key, index[key], installing=False)


def _load_reference(library, key, ref, *, installing):
    path = library.data / "results" / f"{key}.json.gz"
    try:
        with gzip.open(path, "rb") as source:
            text = source.read(_MAX_REFERENCE_BYTES + 1)
        if len(text) > _MAX_REFERENCE_BYTES:
            raise ValueError("Reference exceeds the supported size")
        text = text.decode("utf-8")
        data = json.loads(text)
        del text
        # During import, SQLite validates each compact row inside the transaction.
        history.check_reference(data, rows=not installing)
        meta = data["meta"]
        if (
            data["digest"] != ref["digest"]
            or meta["id"] != key
            or meta["identity"] != ref["identity"]
            or meta["config"]["days"] != ref["days"]
        ):
            raise ValueError("Mismatched reference metadata")
        report = data["report"]
    except (
        EOFError,
        ValueError,
        KeyError,
        TypeError,
        gzip.BadGzipFile,
        zlib.error,
        RecursionError,
    ) as exc:
        raise ValueError("Reference index differs from its data") from exc
    if report:
        if report["kind"] in {"training", "finals"}:
            formal.verify(report)
        elif report["kind"] == "audit":
            followup.verify(report)
        if data["items"] != [header(row) for row in report["rounds"]]:
            raise ValueError("Reference index differs from its saved puzzles")
    return data


def install_references(store: History, library: Library):
    for name, ref in references(library).items():
        if store.asset(name) != ref["digest"]:
            store.install(_load_reference(library, name, ref, installing=True))


class Session:
    def __init__(self, library: Library, store: History, key: str, on_progress=None):
        self.library = library
        self.store = store
        self.key = key
        self._condition = threading.Condition()
        self._pause = False
        self._stop = False
        self._closing = False
        self._job = store.get(key)
        self.config = self._job["config"]
        self._base = float(self._job["elapsed"])
        self._start = time.monotonic()
        self._paused_at = None
        self._callback = on_progress
        self._summary = None
        self._suite_totals = None
        self._last_time = 0.0
        self._finished = None
        self._live = {
            "id": key,
            "status": "preparing",
            "phase": "preparing",
            "revision": 0,
            "done": self._job["done"],
            "total": self._job["total"],
            "plays": self._job["plays"],
            "attempts": self._job["attempts"],
            "config": self.config,
        }

    def elapsed(self):
        if self._finished is not None:
            return self._finished
        return round(self._base + (self._paused_at or time.monotonic()) - self._start, 3)

    def live(self):
        with self._condition:
            summary = self._summary or {}
            return copy.deepcopy(
                {
                    **self._live,
                    "elapsed": self.elapsed(),
                    "adaptive": summary.get("adaptive"),
                    "control": summary.get("control"),
                }
            )

    def _publish(self, **fields):
        with self._condition:
            self._live.update(fields)
            self._live["revision"] += 1
            if self._callback is not None:
                self._callback(self.live())

    def _state(self, status, error=None):
        # Only the worker reaches these boundaries. UI requests set transitional
        # states while an in-flight row may still be waiting for SQLite to commit.
        if self._suite_totals is not None and status in {"paused", "cancelled", "interrupted", "failed"}:
            snapshot = self._suite_totals.report()
            if snapshot["pairs"] != self.store.get(self.key)["done"]:
                # A failed insert may have left the in-memory counters one row ahead.
                snapshot = suite.summarize(self.store.stream(self.key))
            self._summary = snapshot
        self.store.state(self.key, status, elapsed=self.elapsed(), error=error, summary=self._summary)
        self._publish(status=status, error=error)

    def action(self, name):
        with self._condition:
            if self._live["status"] not in ACTIVE:
                raise Busy("The run has finished")
            if name == "pause" and not self._pause and not self._stop:
                self._state("pausing")
                self._pause = True
            elif name == "resume" and self._pause and not self._stop:
                self._pause = False
            elif name in {"cancel", "close"}:
                self._closing = name == "close"
                self._stop = True
                # Even a full disk must not strand a paused worker during shutdown.
                self._condition.notify_all()
                self._state("stopping")
                return
            else:
                raise Busy("That control does not apply to this run")
            self._condition.notify_all()

    def _gate(self):
        # Never wait with an isolated reader blocked on a feedback pipe.
        with self._condition:
            if self._pause and not self._stop:
                self._paused_at = time.monotonic()
                self._state("paused")
                self._condition.wait_for(lambda: not self._pause or self._stop)
                self._start += time.monotonic() - self._paused_at
                self._paused_at = None
            if self._stop:
                raise _Cancelled
            if self._live["status"] in {"paused", "pausing"}:
                self._state("running")

    def _formal_event(self, event):
        flag = event["event"]
        base = {k: event[k] for k in ("event", "phase", "round", "date", "puzzle_id")}
        if self.config["kind"] == "practice":
            base["phase"] = "practice"
        if flag == "sealed":
            self._gate()
            self.store.seal(self.key, event)
            choice = event["choice"]
            self._publish(
                **base,
                choice_id=choice["id"],
                selection=choice["selection"],
                forecast=choice["forecast"],
                grid=choice["grid"],
                words=choice["words"],
                moves=[],
                scores=None,
                update=None,
                state=event["state_before"],
            )
        elif flag == "attempt":
            moves = [*self._live.get("moves", []), {"persona": event["persona"], **event["attempt"]}]
            self._publish(**base, moves=moves, attempts=self._live["attempts"] + 1)
        elif flag == "completed":
            self.store.seal(self.key, event)
            row = event["result"]
            self._publish(
                **base,
                scores=row["metrics"]["solved"],
                state=row["state_after"],
                update=row.get("update"),
                last_metrics=row["metrics"],
                plays=self._live["plays"] + len(row["puzzle"]["plays"]),
                done=self._live["done"] + int(event["phase"] != "control"),
                results=[*self._live.get("results", []), {**base, "scores": row["metrics"]["solved"]}],
            )
            self._gate()
        elif flag == "frozen":
            self._publish(**base, state=event["frozen_state"])

    def _formal(self, editions):
        # A recovered formal run deliberately reproduces and validates its prefix.
        self._publish(done=0, plays=0, attempts=0, results=[])
        if self.config["kind"] == "training":
            report = formal.train(
                editions,
                seed=self.config["seed"],
                sample_size=self.config["sample_size"],
                on_event=self._formal_event,
            )
        else:
            row = formal.evaluate_one(
                editions[0],
                initial_state(),
                puzzle_id="practice-1",
                seed=self.config["seed"],
                sample_size=self.config["sample_size"],
                on_event=self._formal_event,
            )
            report = {"format": 1, "kind": "practice", "rounds": [row], "summary": row["metrics"]}
            report["digest"] = digest(report)
        for i, row in enumerate(report["rounds"], 1):
            if i <= self._job["done"]:
                if self.store.one(self.key, i)[0] != header(row):
                    raise ValueError("A completed round changed during recovery")
            else:
                self.store.add(self.key, row, self.elapsed())
        return report["summary"], report

    def _restore_suite(self):
        # Recover before the first pause or stop, even if it arrives during preparation.
        summary = suite.SuiteSummary()
        stored = self._job["done"]
        start, partial = divmod(stored, 5)
        resume = {}
        for old in self.store.stream(self.key):
            summary.add(old)
            if old["index"] >= start:
                resume[old["round"]] = old
        if len(resume) != partial:
            raise ValueError("Incomplete journal has a gap")
        self._suite_totals = summary
        if stored:
            self._summary = summary.report()
        return resume

    def _suite(self, lookup, resume):
        cfg = self.config
        summary = self._suite_totals
        seen = self._job["done"]
        start, partial = divmod(seen, 5)
        self._gate()

        def accept(row):
            nonlocal seen
            if row["index"] == start and row["round"] <= partial:
                if row != resume[row["round"]]:
                    raise ValueError("Saved prefix changed while resuming")
                return
            summary.add(row)
            due = time.monotonic() - self._last_time >= 0.5
            snapshot = summary.report() if due else None
            view = self.store.add(self.key, row, self.elapsed(), snapshot)
            if due:
                self._last_time = time.monotonic()
                self._summary = snapshot
            seen += 1
            self._publish(
                phase="practice",
                done=seen,
                round=row["round"],
                trial=row["index"] + 1,
                date=row["date"],
                latest=view,
                explanation=row["explanation"],
                state=row["state_after"],
                scores=row["adaptive"]["solved"],
                plays=self._live["plays"] + view["plays"],
                attempts=self._live["attempts"] + view["attempts"],
            )
            self._gate()

        blocks = [[lookup[day] for day in block] for block in cfg["blocks"]]
        if start < cfg["trials"]:
            for row in suite.iter_pairs(
                blocks,
                trials=cfg["trials"],
                refresh=cfg.get("refresh", 0),
                start=start,
                seed=cfg["seed"],
                sample_size=cfg["sample_size"],
            ):
                accept(row)
        return summary.report(), None

    def execute(self):
        try:
            cfg = self.config
            if self._job["identity"] != self.library.identity(cfg["days"]):
                raise ValueError("Engine or input data changed. Start a new run with this revision.")
            self._state("preparing")
            resume = self._restore_suite() if cfg["kind"] == "suite" else None
            editions = {}
            for n, day in enumerate(cfg["days"]):
                self._gate()
                self._publish(phase="preparing", date=day, prepared=n)
                editions[day] = self.library.edition(day, cfg["budget"])
            self.store.manifest(self.key, {d: e.manifest for d, e in editions.items()})
            self._gate()
            self._state("running")
            if cfg["kind"] == "suite":
                summary, report = self._suite(editions, resume)
            else:
                summary, report = self._formal(list(editions.values()))
            self._finished = self.elapsed()
            self._summary = summary
            self.store.finish(self.key, elapsed=self.elapsed(), summary=summary, report=report)
            saved = self.store.get(self.key)
            self._publish(
                status="completed", done=saved["done"], plays=saved["plays"], attempts=saved["attempts"]
            )
        except _Cancelled:
            self._finished = self.elapsed()
            self._state("interrupted" if self._closing else "cancelled")
        except Exception as exc:
            self._finished = self.elapsed()
            logging.exception("Run %s failed", self.key)
            self._state("failed", str(exc)[:320] or "Experiment failed")
        finally:
            self._suite_totals = None
        return self.store.get(self.key)


class Manager:
    """Serialize experiment requests while the browser explores existing results."""

    def __init__(self, library: Library, store: History):
        self.library = library
        self.store = store
        self._lock = threading.RLock()
        self._session = None
        self._thread = None

    def live(self):
        with self._lock:
            return self._session.live() if self._session else None

    @staticmethod
    def _execute(session: Session):
        try:
            session.execute()
        except Exception:
            # Normal failures are written and published by Session.execute.
            # If recording that failure itself failed, the UI and CLI still need
            # a terminal state. On reopen, History marks unfinished rows interrupted.
            logging.exception("Unable to finish saving %s", session.key)
            if session.live()["status"] not in ACTIVE:
                return
            session._publish(
                status="failed",
                error=(
                    "The worker stopped before it could save its status. "
                    "Keep the journal, check disk space and permissions, then restart and resume."
                ),
            )

    def _check_idle(self):
        if self._thread and self._thread.is_alive():
            raise Busy("Finish or stop the active run first")

    def _launch(self, key):
        self._session = Session(self.library, self.store, key)
        self._thread = threading.Thread(
            target=self._execute, args=(self._session,), name="crossword-job", daemon=False
        )
        self._thread.start()
        return key

    def submit(self, spec):
        with self._lock:
            self._check_idle()
            config = configure(spec, self.library)
            key = "run-" + uuid.uuid4().hex[:16]
            self.store.create(key, config, self.library.identity(config["days"]), count(config))
            return self._launch(key)

    def control(self, key, action):
        with self._lock:
            if action == "resume" and self.store.get(key)["status"] in {
                "interrupted",
                "cancelled",
                "failed",
            }:
                self._check_idle()
                self._launch(key)
            else:
                if (
                    not self._session
                    or self._session.key != key
                    or action not in {"pause", "resume", "cancel"}
                ):
                    raise Busy("Run is not active")
                self._session.action(action)
            return self.live()

    def close(self):
        with self._lock:
            worker = self._thread
            if self._session and worker and worker.is_alive():
                with contextlib.suppress(Busy, sqlite3.Error, OSError):
                    self._session.action("close")
        if worker:
            worker.join()
