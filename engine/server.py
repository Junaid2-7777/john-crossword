"""Private browser interface for one machine. All requests stay on the IPv4 loopback."""

from __future__ import annotations

import csv
import gzip
import io
import json
import logging
import mimetypes
import platform
import re
import secrets
import threading
import zipfile
import zlib
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlsplit

from creator import policy
from creator.validation import LIMITS
from news.acquire import canonical
from news.edition import digest
from solver.reader import MIN_LEAD, MIN_SCORE
from solver.referee import PERSONAS, project

from . import (
    archive_search,
    challenge,
    decision,
    feedback,
    formal,
    jobs,
    ranking,
    results,
    studies,
    transfer,
    verification,
    wording,
)
from .delivery import pretty
from .history import ACTIVE, History
from .library import ROOT, TRAINING, Library

ASSETS = ROOT / "web" / "dashboard.zip"
APP_ID = "john-crossword"
_DATE = r"(\d{4}-\d\d-\d\d)"
_RUN = r"([a-z0-9-]{1,64})"
_PREFIX = "/api/runs/" + _RUN
_ROUND = _PREFIX + r"/rounds/([1-9]\d{0,6})"
_GAME = r"/api/play/" + _RUN + r"/([1-9]\d{0,6})(/control)?"
_STATIC_TYPES = {
    ".html": "text/html; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
    ".woff2": "font/woff2",
    ".svg": "image/svg+xml",
    ".json": "application/json; charset=utf-8",
    ".txt": "text/plain; charset=utf-8",
}
_MAX_BODY = 32_768


class Reply:
    def __init__(
        self, data, kind="application/json; charset=utf-8", name=None, status=200, *, stream=False
    ):
        self.stream = stream
        self.body = data if stream or isinstance(data, bytes) else canonical(data)
        self.kind = kind
        self.name = name
        self.status = status


def _download(data, name):
    return Reply(pretty(data), name=name)


def _display_numbers(value):
    """Preserve exact large counts for the browser without changing any raw JSON export."""
    if isinstance(value, dict):
        return {k: _display_numbers(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_display_numbers(item) for item in value]
    if type(value) is int and abs(value) >= 2**53:
        return f"{value:,}"
    return value


def _progress(live):
    """Keep answers out of the status requests shared with the human Play view."""
    if live is None:
        return None
    hidden = {"grid", "words"}
    if live["status"] not in ACTIVE:
        hidden.add("moves")
    return {field: value for field, value in live.items() if field not in hidden}


def _number(query, key, default):
    text = query.get(key)
    if text is None:
        return default
    if not re.fullmatch(r"[0-9]{1,7}", text):
        raise ValueError(f"Invalid {key}")
    return int(text)


def _paging(query):
    return {"offset": _number(query, "offset", 0), "limit": _number(query, "limit", 25)}


def _csv_cell(value):
    # Imported headers can contain arbitrary strings. Keep negative numeric deltas numeric.
    if isinstance(value, str) and value.lstrip(" \ufeff").startswith(
        ("=", "+", "-", "@", "\t", "\r", "\n", "＝", "＋", "－", "＠")
    ):
        return "'" + value
    return value


def _summary_csv(store, key):
    """Yield UTF-8 batches while the worker can continue appending to the journal."""
    result = io.StringIO(newline="")
    writer = csv.writer(result)
    writer.writerow(
        [
            "position",
            "trial",
            "round",
            "date",
            *PERSONAS,
            *("control_" + who for who in PERSONAS),
            "in_band",
            "mean_distance",
            "adaptive_minus_control",
            "gave_up",
            "early_stops",
            "skipped_entries",
            "layout_seed",
            "selection_seed",
            "plays",
            "attempts",
            "choice",
            "record_sha256",
        ]
    )
    for i, r in enumerate(store.stream(key, headers=True), 1):
        row = (
            r["position"],
            r["trial"],
            r["round"],
            r["date"],
            *(r["scores"][who] for who in PERSONAS),
            *((r["control_scores"] or {}).get(who) for who in PERSONAS),
            r["in_band"],
            r["distance"],
            r["delta"],
            r["gave_up"],
            r.get("early_stops"),
            r.get("skipped"),
            r.get("layout_seed"),
            r.get("selection_seed"),
            r["plays"],
            r["attempts"],
            r["choice_id"],
            r["digest"],
        )
        writer.writerow(_csv_cell(value) for value in row)
        if i % 128 == 0:
            yield result.getvalue().encode()
            result.seek(0)
            result.truncate(0)
    if result.tell():
        yield result.getvalue().encode()


def _gzip_chunks(chunks):
    compressor = zlib.compressobj(level=4, wbits=31)
    for chunk in chunks:
        yield compressor.compress(chunk) + compressor.flush(zlib.Z_SYNC_FLUSH)
    yield compressor.flush()


def _accepts_gzip(header):
    for entry in header.lower().split(","):
        encoding, _, options = entry.partition(";")
        if encoding.strip() == "gzip":
            return not re.fullmatch(r"\s*q\s*=\s*0(?:\.0*)?\s*", options)
    return False


def current_runs(library: Library, store: History, included: set[str] | None = None):
    """Hide obsolete bundled runs. Keep the user's earlier local work exportable."""
    if included is None:
        included = set(jobs.references(library))
    identities = {}
    result = []
    for row in store.runs():
        reference = row["source"] == "reference"
        if reference and row["id"] not in included:
            continue
        dates = tuple(row["config"]["days"])
        if dates not in identities:
            identities[dates] = library.identity(dates) if set(dates) <= set(library.days) else None
        if identities[dates] != row["identity"]:
            if reference:
                continue
            row["unavailable"] = True
        result.append(row)
    return result


class App:
    def __init__(self, library: Library, store: History, *, assets: Path = ASSETS):
        self.library = library
        self.store = store
        self.manager = jobs.Manager(library, store)
        self.ledger = getattr(store, "ledger", None)
        self.verification = verification.Verification(library, ledger=self.ledger)
        self._operations = threading.Lock()
        self.instance = secrets.token_hex(16)
        self.token = secrets.token_urlsafe(32)
        self.assets = assets
        self._archive_lock = threading.Lock()
        self._archive = None
        self._catalogue = None
        self._search = archive_search.Search(self._news_day)
        self.warnings = []
        self.included = None
        self._extra = self._transfer = None
        try:
            published = transfer.publication(library)
            if published:
                self._extra, self._transfer = published
        except studies.INVALID:
            self.warnings.append(
                "The extra-date comparison could not be verified. The other runs remain available."
            )

    def validate_assets(self):
        """Read the same in-memory export the HTTP server will use."""
        try:
            home = self.static("/").body.decode("utf-8")
            paths = re.findall(r'(?:src|href)="(/_next/static/[^"]+)"', home)
            available = set(self._archive.namelist())
            if (
                not all(any(p.endswith(suffix) for p in paths) for suffix in (".css", ".js"))
                or any(p[1:] not in available for p in paths)
                or self._archive.testzip()
            ):
                raise ValueError("Missing or corrupt asset")
        except (
            LookupError,
            ValueError,
            OSError,
            EOFError,
            RuntimeError,
            zipfile.BadZipFile,
            zlib.error,
        ) as exc:
            raise ValueError(
                "Damaged web/dashboard.zip. Restore the bundled dashboard or rebuild it in web/."
            ) from exc

    def static(self, path):
        if path == "/":
            path = "/index.html"
        if not path.startswith("/") or "\\" in path or ".." in path or path.startswith("//"):
            raise LookupError("Unknown resource")
        key = path[1:]
        kind = (
            _STATIC_TYPES.get(Path(path).suffix)
            or mimetypes.guess_type(path)[0]
            or "application/octet-stream"
        )
        with self._archive_lock:
            if self._archive is None:
                # Hold the small static export in memory. A rebuilt archive can
                # replace the file on Windows without invalidating this session.
                self._archive = zipfile.ZipFile(io.BytesIO(self.assets.read_bytes()), "r")
            try:
                return Reply(self._archive.read(key), kind)
            except KeyError as exc:
                raise LookupError("Unknown resource") from exc

    def close(self):
        with self._operations:
            self.verification.close()
            self.manager.close()
        with self._archive_lock:
            if self._archive:
                self._archive.close()
        self.store.close()

    def catalogue(self):
        if self._catalogue is None:
            self._catalogue = transfer.catalogue(self.library.list(), self._extra)
        return self._catalogue

    def _news_day(self, day):
        if self._extra and day in self._extra.days:
            return self._extra.day(day)
        return self.library.day(day)

    def _placements(self, key, position, control):
        from . import placement, suite

        run = self.store.get(key)
        config = run["config"]
        if self.library.identity(config["days"]) != run["identity"]:
            raise ValueError("Open this run at its original revision to reconstruct the grid search")
        detail = jobs.resolve(self.library, self.store, key, position)
        side = detail.get("control") if control else detail
        if not side:
            raise LookupError("There is no control for this puzzle")
        edition = self.library.edition(side["puzzle"]["news_date"], budget=config["budget"])
        if run["kind"] == "suite":
            trial = detail["header"]["trial"] - 1
            offset = suite.search_offset(trial, len(config["blocks"]), config.get("refresh", 0))
            edition = edition.for_search(offset)
        return Reply(placement.explain(edition, side["choice"]))

    def runs(self):
        return current_runs(self.library, self.store, self.included)

    def bootstrap(self):
        runs = self.runs()
        playable = [r for r in runs if r["done"] and not r.get("unavailable")]
        default = next((r for r in playable if r["id"] == "ref-training"), None)
        if default is None:
            default = next(iter(playable), None)
        return {
            "token": self.token,
            "app": APP_ID,
            "python": platform.python_version(),
            "library": self.catalogue(),
            "warnings": self.warnings,
            "runs": runs,
            "live": _progress(self.manager.live()),
            "default_run": default["id"] if default else None,
            "position": min(5, default["done"]) if default else None,
            "rules": {
                "limits": LIMITS,
                "reader": {"minimum_score": MIN_SCORE, "minimum_lead": MIN_LEAD},
                "prior": policy.initial_state(),
                "target": [5, 6],
                "max_trials": jobs.MAX_TRIALS,
                "max_seed": jobs.MAX_SEED,
                "training_available": set(TRAINING) <= set(self.library.days),
            },
        }

    def _meta(self, key):
        if self.included is not None and key.startswith("ref-") and key not in self.included:
            raise LookupError("This reference is unavailable in the current revision")
        meta = self.store.get(key, detail=True)
        days = meta["config"]["days"]
        if not set(days) <= set(self.library.days) or self.library.identity(days) != meta["identity"]:
            meta["unavailable"] = True
        report = meta.pop("report")
        if report:
            meta.update(
                {
                    k: report[k]
                    for k in ("digest", "initial_state", "frozen_state", "send_date", "training_digest")
                    if k in report
                }
            )
        return meta

    def _download_run(self, key, which):
        if which == "rounds.csv":
            self.store.get(key)  # Return 404 for unknown runs before sending headers, including HEAD.
            return Reply(
                _summary_csv(self.store, key),
                "text/csv; charset=utf-8",
                key + "-rounds.csv",
                stream=True,
            )
        record = self.store.get(key, detail=True)
        report = record.pop("report")
        if which == "summary.json":
            return _download(record, key + "-summary.json")
        if which == "report.json" and report:
            return _download(report, key + "-report.json")
        if which == "improvement.md" and report and report["kind"] == "training":
            return Reply(
                formal.improvement_log(report).encode(), "text/markdown; charset=utf-8", "improvement.md"
            )
        raise LookupError("This export is unavailable for the selected run")

    def _play_detail(self, key, number, *, control):
        """Keep the puzzle, reader traces and audits on the requested side of a saved pair."""
        if self.included is not None and key.startswith("ref-") and key not in self.included:
            raise LookupError("This reference is unavailable in the current revision")
        detail = jobs.resolve(self.library, self.store, key, number)
        if not control:
            return detail
        target = detail.get("control")
        if not target or not target.get("puzzle"):
            raise LookupError("There is no control for this puzzle")
        if target["puzzle"]["news_date"] != detail["puzzle"]["news_date"]:
            raise ValueError("Control and learning puzzles have different news dates")
        return target

    def _reader_view(self, key, number, who, *, control):
        """Recover the original reader's projection, even on a capped or control replay."""
        if who not in PERSONAS:
            raise ValueError("Choose a reader")
        detail = self._play_detail(key, number, control=control)
        puzzle = detail["puzzle"]
        day = puzzle["news_date"]
        manifests = self._meta(key)["manifests"] or {}
        if day not in manifests:
            raise LookupError("Missing reading edition")
        available = self.library.day(day).articles
        ids = manifests[day]["article_ids"]
        if not all(item in available for item in ids):
            raise ValueError("The recorded articles are unavailable")
        view = project(puzzle, [available[item] for item in ids], who)
        expected = detail["audits"][who]["view_hash"]
        if digest(view) != expected:
            raise ValueError("This edition differs from the recorded reader input")
        return detail, view

    def _reading(self, key, number, reader, *, control=False):
        """Give a human exactly one reader's texts, including non-puzzle news."""
        detail, view = self._reader_view(key, number, reader, control=control)
        return Reply({"reading": view["reading"], "view_hash": detail["audits"][reader]["view_hash"]})

    def _ranking(self, key, number, who, slot, *, control):
        detail, view = self._reader_view(key, number, who, control=control)
        day = detail["puzzle"]["news_date"]
        articles = self.library.day(day).articles
        selected = self._meta(key)["manifests"][day]["article_ids"]
        return Reply(
            ranking.explain(view, detail["audits"][who], who, slot, day, [articles[k] for k in selected])
        )

    def _order(self, key, number, who, *, control):
        """Analyze a recorded play without changing a live session, challenge or proposal."""
        from solver import reader

        from . import order_effect

        detail, view = self._reader_view(key, number, who, control=control)
        reading = view.pop("reading")
        if digest(view) != detail["audits"][who]["board_hash"]:
            raise ValueError("This board differs from the recorded reader input")
        return Reply(
            order_effect.analyze(detail["puzzle"], who, reader.index_reading(reading), detail=True)
        )

    def _game(self, key, number, body=None, *, control=False):
        detail = self._play_detail(key, number, control=control)
        puzzle = detail["puzzle"]
        if body is None:
            board = project(puzzle, [], PERSONAS[0])
            return Reply({"date": puzzle["news_date"], "mask": board["mask"], "slots": board["slots"]})
        answers = {w["id"]: w["answer"] for w in puzzle["words"]}
        if set(body) != {"entries"} or not isinstance(body["entries"], dict):
            raise ValueError("Supply guesses by clue ID")
        marks = {}
        for slot, guess in body["entries"].items():
            if (
                slot not in answers
                or not isinstance(guess, str)
                or not re.fullmatch("[A-Z]{3,9}", guess)
            ):
                raise ValueError("Check only complete entries")
            if len(guess) != len(answers[slot]):
                raise ValueError("Wrong entry length")
            marks[slot] = guess == answers[slot]
        return Reply({"matches": marks, "complete": sum(marks.values()) == 8})

    def get(self, path, query):
        if not path.startswith("/api/"):
            return self.static(path)
        if path == "/api/info":
            return Reply(
                {
                    "app": APP_ID,
                    "engine": self.library.code["digest"],
                    "library": self.library.identity(self.library.days),
                    "instance": self.instance,
                }
            )
        if path == "/api/bootstrap":
            return Reply(self.bootstrap())
        if path == "/api/verification":
            return Reply(self.verification.state())
        if path.startswith("/api/benchmarks"):
            if self.ledger is None:
                raise LookupError("No benchmark history is attached to this journal")
            if path == "/api/benchmarks":
                return Reply({**self.ledger.overview(), "warning": self.store.recording_error})
            if path == "/api/benchmarks.json":
                return Reply(self.ledger.snapshot(), name="benchmarks.json", stream=True)
            if m := re.fullmatch(r"/api/benchmarks/([1-9][0-9]{0,8})/timeline", path):
                return Reply(self.ledger.timeline(int(m[1])))
            if m := re.fullmatch(r"/api/benchmarks/([a-f0-9]{24})/rounds", path):
                if query.get("replay") == "1":
                    return Reply(self.store.replay_page(m[1], self.runs(), **_paging(query)))
                return Reply(self.ledger.rounds(m[1], **_paging(query)))
            if m := re.fullmatch(r"/api/benchmarks/([1-9][0-9]{0,8})(\.json)?", path):
                entries = self.ledger.inspect(int(m[1]))
                if not entries:
                    raise LookupError("Unknown benchmark event")
                if m[2]:
                    return _download(entries[0], f"benchmark-{m[1]}.json")
                if query.get("format") == "display":
                    return Reply(_display_numbers(entries[0]))
                return Reply(entries[0])
        if path in {
            "/api/results",
            "/api/results/studies.json",
            "/api/results/transfer.json",
            "/api/results/wording.json",
        }:
            public = (
                {"experiments": [], "files": []}
                if self.included == set()
                else results.overview(self.library, self.store)
            )
            verified = self._transfer and {"training", "audit"} <= {
                r["kind"] for r in public["experiments"]
            }
            if path.endswith("/transfer.json"):
                if not verified:
                    raise LookupError("The extra-date comparison is unavailable")
                return _download(self._transfer, "transfer.json")
            if verified:
                public["transfer"] = {k: v for k, v in self._transfer.items() if k != "rows"}
            if path.endswith("/wording.json"):
                reviews = wording.load(self.library, self.store, public["experiments"])
                if not reviews:
                    raise LookupError("Verified wording records are unavailable")
                return _download(reviews, "wording.json")
            if path == "/api/results" and wording.available(self.library, public["experiments"]):
                public["wording"] = True
            tables = studies.load(self.library, public["experiments"])
            if tables:
                public["studies"] = tables
            if path.endswith("/studies.json"):
                if not tables:
                    raise LookupError("Verified study tables are unavailable")
                return _download(tables, "studies.json")
            return Reply(public)
        if m := re.fullmatch(r"/api/results/([a-zA-Z0-9_-]+\.[a-z]+)", path):
            content, mime = results.download(self.library, self.store, m[1])
            return Reply(content, mime, name=m[1])
        if path == "/api/live":
            return Reply({"live": _progress(self.manager.live())})
        if path == "/api/runs":
            return Reply({"items": self.runs(), "live": _progress(self.manager.live())})
        if (
            self.included is not None
            and (m := re.match(r"/api/(?:runs|play)/(ref-[a-z0-9-]+)(?:/|$)", path))
            and m[1] not in self.included
        ):
            raise LookupError("This reference is unavailable in the current revision")
        if m := re.fullmatch(_PREFIX, path):
            return Reply(self._meta(m[1]))
        if m := re.fullmatch(
            _PREFIX + r"/(rounds\.csv|report\.json|summary\.json|improvement\.md)", path
        ):
            return self._download_run(m[1], m[2])
        if m := re.fullmatch(_PREFIX + "/rounds", path):
            self.store.get(m[1])
            return Reply(
                self.store.page(
                    m[1],
                    day=query.get("day"),
                    outcome=query.get("outcome", "all"),
                    turn=_number(query, "round", None),
                    **_paging(query),
                )
            )
        if m := re.fullmatch(_ROUND + "/rates", path):
            return Reply(decision.inspect(self.library, self.store, m[1], int(m[2])))
        if m := re.fullmatch(_ROUND + r"/feedback(\.json)?", path):
            if query:
                raise ValueError("Trace the earlier guesses from this trial only")
            result = feedback.inspect(self.library, self.store, m[1], int(m[2]))
            return _download(result, f"{m[1]}-{m[2]}-feedback.json") if m[3] else Reply(result)
        if m := re.fullmatch(_ROUND + r"(/control)?/placements", path):
            return self._placements(m[1], int(m[2]), bool(m[3]))
        if m := re.fullmatch(_ROUND + r"(/control)?/ranking/([a-z_]{1,40})/([1-9]\d?[AD])", path):
            if query:
                raise ValueError("Use one recorded entry and the original reader view")
            return self._ranking(m[1], int(m[2]), m[4], m[5], control=bool(m[3]))
        if m := re.fullmatch(_ROUND + r"(/control)?/order/([a-z_]{1,40})", path):
            if query:
                raise ValueError("Only the original recorded reading is available")
            return self._order(m[1], int(m[2]), m[4], control=bool(m[3]))
        if m := re.fullmatch(_ROUND + r"(?:/(puzzle|control|trace)\.json)?", path):
            detail = jobs.resolve(self.library, self.store, m[1], int(m[2]))
            if not m[3]:
                return Reply(detail)
            if m[3] == "trace":
                return _download(detail, f"{m[1]}-{m[2]}-trace.json")
            target = detail.get("control") if m[3] == "control" else detail
            if not target:
                raise LookupError("There is no control for this puzzle")
            puzzle = target["puzzle"]
            return _download(puzzle, puzzle["puzzle_id"] + ".json")
        if m := re.fullmatch(_GAME + "/reading", path):
            if set(query) != {"reader"}:
                raise ValueError("Choose a reader without additional filters")
            return self._reading(m[1], int(m[2]), query["reader"], control=bool(m[3]))
        if m := re.fullmatch(_GAME, path):
            return self._game(m[1], int(m[2]), control=bool(m[3]))
        if path == "/api/news/datasets.json":
            return _download(self.catalogue(), "datasets.json")
        if path == "/api/news/search":
            if set(query) - {"mode", "topic", "q", "run", "offset", "limit"}:
                raise ValueError("Unknown archive filter")
            manifests = None
            if query.get("run"):
                run = self._meta(query["run"])
                if run.get("unavailable") or not run.get("manifests"):
                    raise LookupError("The selected run has no available reading list")
                manifests = run["manifests"]
            return Reply(
                self._search.query(
                    [entry["date"] for entry in self.catalogue()["editions"]],
                    mode=query.get("mode", "reports"),
                    term=query.get("q", ""),
                    topic=query.get("topic", "all"),
                    manifests=manifests,
                    **_paging(query),
                )
            )
        if m := re.fullmatch("/api/news/" + _DATE + r"/([a-f0-9]{16})", path):
            return Reply(self._news_day(m[1]).story(m[2]))
        if m := re.fullmatch("/api/news/" + _DATE, path):
            day = self._news_day(m[1])
            selected = None
            if query.get("run"):
                run = self._meta(query["run"])
                manifest = (run["manifests"] or {}).get(m[1])
                if not manifest:
                    raise LookupError("That run did not read this edition")
                selected = set(manifest["article_ids"])
            return Reply(
                day.query(
                    term=query.get("q", ""),
                    topic=query.get("topic", "all"),
                    selected=selected,
                    **_paging(query),
                )
            )
        if m := re.fullmatch("/api/bank/" + _DATE, path):
            day = self._news_day(m[1])
            return Reply(
                {
                    "date": m[1],
                    "digest": day.bank["digest"],
                    "stats": day.bank["stats"],
                    "candidates": day.bank["candidates"],
                }
            )
        raise LookupError("Unknown endpoint")

    def post(self, path, body):
        if not isinstance(body, dict):
            raise ValueError("Expected an object")
        if m := re.fullmatch(_GAME + "/check", path):
            return self._game(m[1], int(m[2]), body, control=bool(m[3]))
        if m := re.fullmatch(_GAME + "/challenge", path):
            detail = self._play_detail(m[1], int(m[2]), control=bool(m[3]))
            return Reply(challenge.grade(detail["puzzle"], body))
        # The CPU worker and the verifier are mutually exclusive even when two
        # browser tabs send requests at once. Checking a personal guess is cheap.
        with self._operations:
            return self._operation(path, body)

    def _operation(self, path, body):
        if self.verification.state()["status"] == "running":
            raise jobs.Busy("Verification is running. Wait for it to finish before starting a run.")
        if path == "/api/verification":
            if body:
                raise ValueError("Verification uses only the included files")
            if (self.manager.live() or {}).get("status") in ACTIVE:
                raise jobs.Busy("Finish the active run before checking the included files")
            needed = {"ref-training", "ref-audit", "ref-finals"}
            if self.included is None or not needed <= self.included:
                raise LookupError("All three published experiments are required for verification")
            return Reply(self.verification.start(), status=202)
        if path == "/api/runs":
            key = self.manager.submit(body)
            return Reply({"id": key, "live": _progress(self.manager.live())}, status=202)
        if m := re.fullmatch(_PREFIX + r"/(pause|resume|cancel)", path):
            return Reply({"live": _progress(self.manager.control(m[1], m[2]))})
        raise LookupError("Unknown endpoint")


class LocalServer(ThreadingHTTPServer):
    daemon_threads = True
    request_queue_size = 32
    allow_reuse_address = False

    def __init__(self, app: App, port=0):
        self.app = app
        super().__init__(("127.0.0.1", port), Handler)
        self.hosts = {f"127.0.0.1:{self.server_port}", f"localhost:{self.server_port}"}
        self.url = f"http://127.0.0.1:{self.server_port}/"


class Handler(BaseHTTPRequestHandler):
    server_version = "John"
    sys_version = ""
    protocol_version = "HTTP/1.1"

    def setup(self):
        super().setup()
        self.connection.settimeout(12)

    def handle(self):
        # A closing tab can reset an idle keep-alive socket between requests.
        try:
            super().handle()
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            self.close_connection = True

    def log_message(self, format, *args):
        pass

    def _check(self):
        host = self.headers.get("Host")
        if host not in self.server.hosts or len(self.headers.get_all("Host", [])) != 1:
            raise PermissionError("Use the local dashboard address")
        if self.headers.get("Origin") not in (None, "http://" + host):
            raise PermissionError("Only the local dashboard can reach the engine")
        if self.headers.get("Sec-Fetch-Site") not in (None, "none", "same-origin"):
            raise PermissionError("Open this page directly on localhost")
        if self.command == "POST":
            token = self.headers.get("X-John-Session", "")
            if not token.isascii() or not secrets.compare_digest(token, self.server.app.token):
                raise PermissionError("Reload the dashboard to refresh this session")

    def _reply(self, response):
        data = response.body
        chunked = response.stream and self.request_version == "HTTP/1.1"
        compressed = (
            (response.stream or len(data) > 2048)
            and _accepts_gzip(self.headers.get("Accept-Encoding", ""))
            and (response.kind.startswith(("text/", "application/json", "image/svg")))
        )
        if compressed:
            data = (
                _gzip_chunks(data) if response.stream else gzip.compress(data, compresslevel=4, mtime=0)
            )
        self.send_response(response.status)
        self.send_header("Content-Type", response.kind)
        if not response.stream:
            self.send_header("Content-Length", str(len(data)))
        elif chunked:
            self.send_header("Transfer-Encoding", "chunked")
        else:
            self.send_header("Connection", "close")
            self.close_connection = True
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; base-uri 'none'; frame-ancestors 'none'; object-src 'none';"
            " script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; font-src 'self' data:;"
            " img-src 'self' data: blob:; connect-src 'self'; form-action 'self'",
        )
        if compressed:
            self.send_header("Content-Encoding", "gzip")
            self.send_header("Vary", "Accept-Encoding")
        if response.name:
            if not re.fullmatch(r"[A-Za-z0-9._-]+", response.name):
                raise ValueError("Invalid file name")
            self.send_header("Content-Disposition", f'attachment; filename="{response.name}"')
        self.end_headers()
        if self.command == "HEAD":
            return
        if not response.stream:
            self.wfile.write(data)
            return
        for chunk in data:
            if chunk:
                if chunked:
                    chunk = f"{len(chunk):X}\r\n".encode() + chunk + b"\r\n"
                self.wfile.write(chunk)
        if chunked:
            self.wfile.write(b"0\r\n\r\n")

    def _route(self):
        self._check()
        target = urlsplit(self.path)
        if target.scheme or target.netloc or len(self.path) > 2048:
            raise ValueError("Use a local route")
        path = unquote(target.path)
        if self.command != "POST":
            params = parse_qs(target.query, max_num_fields=12)
            return self.server.app.get(path, {k: v[-1] for k, v in params.items()})
        if self.headers.get_content_type() != "application/json" or self.headers.get(
            "Transfer-Encoding"
        ):
            raise ValueError("Expected a JSON request")
        size = int(self.headers.get("Content-Length", "0"))
        if size <= 0 or size > _MAX_BODY or len(self.headers.get_all("Content-Length", [])) != 1:
            raise ValueError("Invalid request size")
        return self.server.app.post(path, json.loads(self.rfile.read(size)))

    def do_GET(self):
        try:
            response = self._route()
        except Exception as exc:
            if isinstance(exc, PermissionError):
                status = HTTPStatus.FORBIDDEN
            elif isinstance(exc, LookupError):
                status = HTTPStatus.NOT_FOUND
            elif isinstance(exc, jobs.Busy):
                status = HTTPStatus.CONFLICT
            elif isinstance(exc, (TypeError, ValueError)):
                status = HTTPStatus.BAD_REQUEST
            else:
                logging.exception("Local request failed")
                status = HTTPStatus.INTERNAL_SERVER_ERROR
            self.close_connection = True
            message = (
                str(exc) if status < 500 else "Local engine error. See the Python window for details."
            )
            response = Reply({"error": message}, status=status)
        try:
            self._reply(response)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError, TimeoutError):
            self.close_connection = True
        except Exception:
            # Headers are already committed. An incomplete chunked body signals
            # failure to the client without mixing error text into its download.
            logging.exception("Local response interrupted")
            self.close_connection = True

    do_POST = do_GET
    do_HEAD = do_GET
