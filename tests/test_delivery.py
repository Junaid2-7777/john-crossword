"""Run a complete miniature release from invented articles in an empty directory."""

import io
import json
import tempfile
import unittest
from contextlib import closing, redirect_stdout
from datetime import date, timedelta
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from engine import delivery, jobs, library, suite
from engine.history import History
from engine.ledger import Ledger
from engine.recording import RecordingHistory
from news import acquire
from news.edition import digest
from tests.test_history import FixtureLibrary
from tests.test_suite import _edition
from tools import benchmarks, protocol, release

_DAYS = tuple(f"2001-01-{n:02d}" for n in range(1, 23))
_PRACTICE, _TRAINING, _AUDIT = _DAYS[:10], _DAYS[10:15], _DAYS[15:17]
_FINALS = (*_DAYS[17:19], _DAYS[20])
_SEND, _BACKUP = _DAYS[21], _DAYS[20]
_SCHEDULE = {"training": _TRAINING, "audit": _AUDIT, "finals": _FINALS}


class PaperLibrary(library.Library):
    """Keep real edition construction, date scoping, caching and input fingerprints."""

    # The test stories have no parser labels or GUI source excerpts.
    inspect = FixtureLibrary.inspect

    def __init__(self, data, *, allowed_days):
        super().__init__(data, allowed_days=(), layout_limit=16, layout_seed=11, max_nodes=500)
        self.days = tuple(allowed_days)
        self.blocks = [list(_PRACTICE[:5]), list(_PRACTICE[5:])] if self.days == _PRACTICE else []

    def _open(self, day):
        if day not in self.days or day not in _DAYS:
            raise LookupError(day)
        source = _edition("01", extra=day in (*_AUDIT, *_FINALS))
        pack = source.pack
        del pack["digest"]
        for article in pack["articles"]:
            article["published_date"] = day
        live = day == _FINALS[-1]
        retrieved = date.fromisoformat(day) + timedelta(days=0 if live else 1)
        checked = f"{retrieved}T04:31:00+05:30"
        pack.update(
            date=day,
            retrieved_at=checked,
            index_count=len(pack["articles"]),
            index_hash=digest(pack["articles"]),
        )
        if live:
            pack["coverage_through"] = checked
        pack["digest"] = digest(pack)
        bank = {"edition_digest": pack["digest"], "candidates": source.candidates}
        bank["digest"] = digest(bank)
        return SimpleNamespace(pack=pack, bank=bank)

    def _read(self, day):
        return self._snapshot(day)

    def verify_inputs(self, days, *, rebuild=False):
        # Recreate the fixture instead of relying on an external parser or corpus.
        for day in days:
            if not rebuild or self.day(day) != self._open(day):
                raise ValueError(f"Fixture changed for {day}")


class DeliveryTests(unittest.TestCase):
    def test_exports_are_byte_exact_except_checked_out_markdown_and_json(self):
        with tempfile.TemporaryDirectory() as root:
            for name in ("results.pdf", "bundle.zip", "archive.gz", "data.bin"):
                target = Path(root) / name
                delivery.write(target, b"one\r\ntwo")
                delivery.write(target, b"one\r\ntwo")
                with self.assertRaises(FileExistsError):
                    delivery.write(target, b"one\ntwo")
            for name in ("answers.json", "notes.md"):
                target = Path(root) / name
                target.write_bytes(b"one\r\ntwo")
                delivery.write(target, b"one\ntwo")
                with self.assertRaises(FileExistsError):
                    delivery.write(target, b"one\nthree")

    def setUp(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(redirect_stdout(io.StringIO()))
        self.data = root / "data"
        self.data.mkdir()
        self.folder = root / "submission"
        self.journal = root / "private.sqlite3"

        def open_library(data=None, *, allowed_days=()):
            if data is not None:  # The release tool reads back its staged archive.
                self.assertTrue(data.is_relative_to(self.data))
                return library.Library(data, allowed_days=())
            return PaperLibrary(self.data, allowed_days=allowed_days)

        # Two trials visit both practice blocks once for each reading budget.
        # The registered evaluation keeps all five, two and three days.
        budgets = release.BUDGETS
        bounds = date.fromisoformat(_PRACTICE[0]), date.fromisoformat(_PRACTICE[-1])
        self.enterContext(patch.object(suite, "DEVELOPMENT_WINDOW", bounds))
        for module in (library, release, jobs, protocol):
            self.enterContext(patch.multiple(module, DEVELOPMENT=_PRACTICE, TRAINING=_TRAINING))
        self.enterContext(patch.multiple(library, FIRST_FINALS=_FINALS[:2], AUDIT=_AUDIT))
        self.enterContext(
            patch.multiple(delivery, SUBMISSION=self.folder, TRAINING=_TRAINING, AUDIT=_AUDIT)
        )
        self.enterContext(patch.multiple(release, Library=open_library, TRIALS=2, AUDIT=_AUDIT))
        self.enterContext(patch.object(acquire, "CACHE", root / "cache"))
        self.enterContext(patch.object(acquire, "stamp", return_value=f"{_PRACTICE[-1]}T18:00:00+05:30"))
        window = dict(
            protocol.WINDOW,
            primary=_SEND,
            backup=_BACKUP,
            primary_date=_FINALS[-1],
            backup_date=_DAYS[19],
        )
        self.enterContext(
            patch.multiple(
                protocol,
                Library=open_library,
                DATA=self.data,
                AUDIT=_AUDIT,
                FIRST_FINALS=_FINALS[:2],
                DOCUMENT=root / "docs" / "experiment.json",
                COVERAGE=root / "docs" / "build" / "date_decision.json",
                ASSUMED_SEND=_SEND,
                EARLIER_SEND=_BACKUP,
                SENDS=(_SEND, _BACKUP),
                WINDOW=window,
                EVIDENCE=tuple(f"ref-practice-{budget}-2" for budget in budgets),
            )
        )

    def _record_first_inventory(self, books):
        day = _FINALS[-1]
        pack = books.day(day).pack
        check = {
            "date": day,
            "checked_at": pack["retrieved_at"],
            "reason": "eligible",
            "index_count": pack["index_count"],
            "index_hash": pack["index_hash"],
            "articles": len(pack["articles"]),
            "pool_digest": books.edition(day).manifest["pool_digest"],
        }
        self.assertEqual(protocol.record_window([check])["send_date"], _SEND)

    def test_registered_release_verifies_and_reproduces_after_restarting(self):
        ledger = Ledger(self.journal.with_name("benchmarks.json"))
        with closing(RecordingHistory(self.journal, ledger=ledger)) as store:
            release.benchmark(store, release.BUDGETS, publish=True)
        registration = protocol.seal()
        available = (*_TRAINING, *_AUDIT, *_FINALS)
        books = PaperLibrary(self.data, allowed_days=available)
        reports = {}
        for kind, days in _SCHEDULE.items():
            with closing(RecordingHistory(self.journal, ledger=ledger)) as store:
                reports[kind] = release.official(store, kind)
                key = "official-" + kind
                self.assertEqual(store.get(key)["status"], "completed")
                self.assertEqual(list(store.stream(key)), reports[kind]["rounds"])
                self.assertEqual(tuple(reports[kind]["days"]), days)
                self.assertEqual(jobs.read_bundle(books, "ref-" + kind)["report"], reports[kind])
            if kind == "training":
                self._record_first_inventory(books)
                with self.assertRaisesRegex(ValueError, "Missing follow-up comparison"):
                    release._configured("finals")

        for kind in ("audit", "finals"):
            self.assertEqual(reports[kind]["training_digest"], reports["training"]["digest"])
            self.assertEqual(reports[kind]["frozen_state"], reports["training"]["frozen_state"])
        receipts = delivery.verify(books, folder=self.folder)
        self.assertEqual(protocol.verify_delivery(books, receipts), registration["digest"])
        coverage = benchmarks.check(ledger, archives=books)
        self.assertEqual(len(coverage["published"]["archives"]), 6)
        self.assertEqual(sum(coverage["published"]["archives"].values()), 30 + 5 + 2 + 3)
        self.assertEqual(coverage["journal_totals"]["rounds"], 40)
        self.assertEqual(coverage["matched_journals"], 0)
        with closing(History(self.journal)) as store:
            for kind, count in (("training", 10), ("audit", 4), ("finals", 3)):
                proof = receipts[kind]
                self.assertEqual(proof["wire_checks"], count)
                self.assertEqual(proof["replayed_plays"], count * 3)
                self.assertEqual(proof["report_digest"], reports[kind]["digest"])
                staged = store.staged("official-" + kind)
                self.assertEqual(len(staged), count)
                self.assertEqual(
                    {r["puzzle_id"]: digest(r["result"]["puzzle"]) for r in staged},
                    {r["puzzle_id"]: r["puzzle_digest"] for r in proof["receipts"]},
                )

        # A new process has no warm editions or private journal to rely on.
        reader = PaperLibrary(self.data, allowed_days=available)
        training, finals = delivery.reproduce(reader)
        self.assertEqual((training, finals), (reports["training"], reports["finals"]))
        saved = {p.name: p.read_bytes() for p in self.folder.iterdir()}
        self.assertEqual(saved, delivery.small_files(training, finals))
        self.assertEqual(set(saved), {"improvement.md", "final-1.json", "final-2.json", "final-3.json"})
        for row in finals["rounds"]:
            puzzle = row["puzzle"]
            self.assertEqual(json.loads(saved[puzzle["puzzle_id"] + ".json"]), puzzle)

        self._check_tampering(reader, saved, receipts)

    def _check_tampering(self, reader, saved, receipts):
        altered = json.loads(saved["final-2.json"])
        altered["words"][0]["clue"] += " changed"
        (self.folder / "final-2.json").write_bytes(delivery.pretty(altered))
        with self.assertRaisesRegex(ValueError, "final-2.json differs"):
            delivery.verify(reader, folder=self.folder)

        path = self.data / "results" / "proof-audit.json"
        receipt = json.loads(path.read_bytes())
        receipt["attempts"] += 1
        path.write_bytes(delivery.pretty(receipt))
        with self.assertRaisesRegex(ValueError, "saved audit receipt"):
            protocol.verify_delivery(reader, receipts)

        # Even an internally consistent document cannot redefine the procedure.
        record = json.loads(protocol.DOCUMENT.read_bytes())
        del record["digest"]
        record["creator"]["selection_seed"] += 1
        record["digest"] = digest(record)
        protocol.DOCUMENT.write_bytes(delivery.pretty(record))
        with self.assertRaisesRegex(ValueError, "Registered engine"):
            protocol.verify()
