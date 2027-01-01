"""Recheck the published evidence on demand, without opening a data-collection or journal path."""

from __future__ import annotations

import logging
import threading
import time
import uuid
from contextlib import contextmanager
from copy import deepcopy

from . import brief, delivery, jobs
from .history import utc
from .library import ROOT, Library

STEPS = (*brief.KINDS, "protocol", "page")


@contextmanager
def record_check(ledger, name):
    """Keep proof replays separate from experiments and never store exception messages."""
    results = []
    if ledger is None:
        yield results
        return
    start = time.monotonic()
    key = "verification-" + uuid.uuid4().hex
    common = {"run_id": key, "tool": name, "mode": "check"}
    ledger.add(key + ":start", "verification-start", common)
    try:
        yield results
    except BaseException as exc:
        try:
            ledger.add(
                key + ":failed",
                "verification-failed",
                {
                    **common,
                    "elapsed": round(time.monotonic() - start, 3),
                    "completed": results,
                    "error_type": type(exc).__name__,
                },
            )
        except Exception:
            logging.exception("Could not save the failed check")
        raise
    ledger.add(
        key + ":done",
        "verification",
        {
            **common,
            "elapsed": round(time.monotonic() - start, 3),
            "completed": results,
            "status": "passed",
        },
    )


def proof_step(name, proof):
    """Record public counters and a fingerprint without any private report material."""
    fields = ("digest", "wire_checks", "replayed_plays", "attempts")
    return {"step": name, **{k: proof[k] for k in fields if k in proof}}


def check_release(library: Library, *, progress=print, on_checked=None, ledger=None):
    """Keep the terminal and the local interface on the same verification path."""
    with record_check(ledger, "verify") as completed:

        def checked(name, proof):
            if on_checked:
                on_checked(name, proof)
            completed.append(proof_step(name, proof))

        _check(library, progress, checked)


def _check(library, progress, on_checked):
    from tools import protocol

    receipts = delivery.verify(library, progress=progress, on_checked=on_checked)
    stamp = protocol.verify_delivery(library, receipts)
    if on_checked:
        on_checked("protocol", {"digest": stamp})
    progress(f"PASS  Date selection, all three receipts and registered procedure {stamp}")
    page = brief.verify(ROOT, stamp, receipts)
    if on_checked:
        on_checked("page", {"digest": page})
    progress(f"PASS  One-page report {page}")


class _Closing(Exception):
    """The local server stopped between two groups of checks."""


class Verification:
    """At most one transient check. Never count these replays as training or new results."""

    def __init__(self, library: Library, ledger=None):
        self.library = library
        self.ledger = ledger
        self._lock = threading.Lock()
        self._thread = None
        self._closing = False
        self._status = "idle"
        self._completed = []
        self._began = None
        self._finished = None
        self._elapsed = None
        self._error = None

    def state(self):
        with self._lock:
            elapsed = self._elapsed
            if self._status == "running":
                elapsed = time.monotonic() - self._began
            return {
                "status": self._status,
                "completed": deepcopy(self._completed),
                "elapsed": round(elapsed, 2) if elapsed is not None else None,
                "finished": self._finished,
                "error": self._error,
            }

    def start(self):
        with self._lock:
            if self._closing or self._status == "running":
                raise jobs.Busy("The current check is still running")
            self._began = time.monotonic()
            self._status = "running"
            self._completed = []
            self._finished = self._elapsed = self._error = None
            worker = threading.Thread(target=self._run, daemon=False, name="verify-published-results")
            try:
                worker.start()
            except RuntimeError:
                self._status = "idle"
                raise
            self._thread = worker
        return self.state()

    def _record(self, name, proof):
        with self._lock:
            if self._closing:
                raise _Closing
            if name != STEPS[len(self._completed)]:
                raise ValueError("Unexpected verification sequence")
            item = {"step": name, "digest": proof["digest"]}
            if name in brief.KINDS:
                item.update({k: proof[k] for k in ("wire_checks", "replayed_plays", "attempts")})
            self._completed.append(item)

    def _run(self):
        status, error = "failed", None
        try:
            # Open fresh snapshots so a changed file cannot pass through the UI's caches.
            fresh = Library(self.library.data)
            if fresh.code != self.library.code or fresh.days != self.library.days:
                raise ValueError("Files changed since startup. Restart the local dashboard and retry.")
            check_release(fresh, progress=lambda _: None, on_checked=self._record, ledger=self.ledger)
            if len(self._completed) != len(STEPS):
                raise ValueError("Missing verification steps")
            status = "passed"
        except _Closing:
            status = "stopped"
        except Exception as exc:
            logging.exception("Release verification failed")
            error = str(exc)[:320] or "Could not verify the published results"
        finally:
            with self._lock:
                self._elapsed = time.monotonic() - self._began
                self._status = status
                self._error = error
                self._finished = utc()

    def close(self):
        with self._lock:
            self._closing = True
            worker = self._thread
        if worker:
            worker.join()
