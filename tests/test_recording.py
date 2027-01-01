"""Journal-to-ledger integration, including archived work and interruption recovery."""

from __future__ import annotations

import json
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

from engine import formal, jobs, recording, suite
from engine.history import History, _pack, header
from engine.ledger import Ledger
from tests.test_history import FixtureLibrary
from tools import benchmarks


class RecordingTest(unittest.TestCase):
    def setUp(self):
        self.home = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.log = Ledger(self.home / "benchmarks.json")
        self.path = self.home / "history.sqlite3"
        self.lib = FixtureLibrary()
        self.cfg = jobs.configure({"trials": 2, "sample_size": 1}, self.lib)

    def run_store(self, path=None):
        return recording.RecordingHistory(path or self.path, ledger=self.log)

    def rows(self, event):
        rows = json.loads(self.log.path.read_bytes())["events"]
        return [row["data"] for row in rows if row["event"] == event]

    def play(self, store, name="run"):
        store.create(name, self.cfg, self.lib.identity(self.cfg["days"]), jobs.count(self.cfg))
        return jobs.Session(self.lib, store, name).execute()

    def test_incomplete_progress_is_preserved_and_resumed_once(self):
        pairs = []
        suite.run([list(self.lib.editions.values())], trials=2, sample_size=1, on_pair=pairs.append)
        with closing(self.run_store()) as store:
            store.create("same", self.cfg, self.lib.fingerprint, 10)
            store.state("same", "running", elapsed=0)
            uid = recording.execution_id(store.get("same"))
            for row in pairs[:6]:
                store.add("same", row, 0.1)
            self.assertGreaterEqual(self.log.cursor(uid)["through"], 5)
            store.state("same", "paused", elapsed=0.2)
            self.assertEqual(self.log.cursor(uid)["through"], 6)
            self.assertEqual(self.log.cursor(uid)["status"], "paused")
        with closing(self.run_store()) as store:
            self.assertEqual(self.log.cursor(uid)["status"], "interrupted")
            session = jobs.Session(self.lib, store, "same")
            self.assertEqual(session.execute()["status"], "completed")
            self.assertEqual(self.log.cursor(uid)["through"], 10)
        expected = [recording.round_values(header(p)) for p in pairs]
        self.assertEqual([row for batch in self.rows("rounds") for row in batch["rows"]], expected)
        self.assertEqual(len(self.rows("run")), 1)
        result = benchmarks.check(self.log, [self.path])
        self.assertEqual(result["journal_totals"]["rounds"], 10)
        self.assertEqual(recording.sync_file(self.log, self.path), 0)

    def test_same_job_name_different_starts_and_copied_journals(self):
        other = self.home / "second.sqlite3"
        for day, path in enumerate((self.path, other), 1):
            with (
                patch("engine.history.utc", return_value=f"2027-01-0{day}T00:00:00.000+00:00"),
                closing(self.run_store(path)) as store,
            ):
                self.assertEqual(self.play(store)["status"], "completed")
        self.assertEqual(len({r["run"] for r in self.rows("run")}), 2)
        copy = self.home / "copy.sqlite3"
        copy.write_bytes(self.path.read_bytes())
        self.assertEqual(recording.sync_file(self.log, copy), 0)
        self.assertEqual(benchmarks.check(self.log, [self.path, other, copy])["runs"], 2)

    def test_read_only_import_never_interrupts_a_writer_and_ignores_reference(self):
        with closing(History(self.path)) as store:
            self.assertEqual(self.play(store)["status"], "completed")
            store.install(jobs.bundle(store, "run", "ref-existing"))
            store.create("current", self.cfg, self.lib.fingerprint, 10)
            self.assertGreater(recording.sync_file(self.log, self.path), 0)
            self.assertEqual(store.get("current")["status"], "preparing")
            store.state("current", "failed", elapsed=0.3, error="private log message")
        self.assertEqual(recording.sync_file(self.log, self.path), 1)
        self.assertEqual([r["journal_id"] for r in self.rows("run")], ["run", "current"])
        self.assertNotIn(b"private log message", self.log.path.read_bytes())
        self.assertEqual(
            benchmarks.check(self.log, [self.path])["status"], {"completed": 1, "failed": 1}
        )

    def test_retry_after_write_failure_catches_up_even_after_process_restart(self):
        with (
            self.assertLogs(level="WARNING"),
            patch.object(self.log, "add_many", side_effect=OSError),
            closing(self.run_store()) as store,
        ):
            self.assertEqual(self.play(store)["status"], "completed")
            self.assertIsNotNone(store.recording_error)
        self.assertEqual(self.log.check()["runs"], 0)
        with closing(self.run_store()) as recovered:
            self.assertIsNone(recovered.recording_error)
        self.assertEqual(benchmarks.check(self.log, [self.path])["status"], {"completed": 1})

    def test_formal_results_keep_exact_seals_and_both_sets_of_scores(self):
        with closing(self.run_store()) as store:
            key = "training"
            cfg = {"kind": "training", "days": self.lib.days}
            store.create(key, cfg, self.lib.fingerprint, 5)
            store.state(key, "running", elapsed=0)

            def observe(event):
                if event["event"] in ("sealed", "completed"):
                    store.seal(key, event)

            report = formal.train(list(self.lib.editions.values()), isolated=False, on_event=observe)
            self.assertEqual(len(self.rows("stage")), 20)
            self.assertEqual(len(self.rows("rounds")), 0)
            for pair in report["rounds"]:
                store.add(key, pair, 0.2)
            store.finish(key, elapsed=1.2, summary=report["summary"], report=report)
        checked = benchmarks.check(self.log, [self.path])
        self.assertEqual(checked["journal_totals"]["plays"], 30)
        self.assertTrue(all(batch["rows"][0][4] for batch in self.rows("rounds")))
        self.assertNotIn(b'"clues"', self.log.path.read_bytes())
        self.assertEqual(recording.sync_file(self.log, self.path), 0)

    def test_reconciliation_catches_a_changed_source_or_lost_position(self):
        with closing(self.run_store()) as store:
            self.play(store)
            mutable = store.one("run", 1)[0]
            mutable["digest"] = "0" * 64
            with store.db:
                store.db.execute("UPDATE items SET header=? WHERE position=1", (_pack(mutable),))
        with self.assertRaisesRegex(ValueError, "differ from SQLite"):
            benchmarks.check(self.log, [self.path])
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("DELETE FROM items WHERE position=5")
        fresh = Ledger(self.home / "other.json")
        with self.assertRaisesRegex(ValueError, "Missing benchmark"):
            recording.sync_file(fresh, self.path)
        self.assertEqual(fresh.check()["runs"], 0)

    def test_copied_journal_cannot_attach_a_suffix_to_a_different_prefix(self):
        pairs = []
        report = suite.run(
            [list(self.lib.editions.values())], trials=2, sample_size=1, on_pair=pairs.append
        )
        with closing(History(self.path)) as store:
            store.create("run", self.cfg, self.lib.fingerprint, 10)
            for index, pair in enumerate(pairs, 1):
                store.add("run", pair, 0.1)
                if index in (2, 5):
                    recording.sync_file(self.log, self.path)
            store.finish("run", elapsed=1.2, summary=report)
            view = store.one("run", 1)[0]
        original = self.log.path.read_bytes()
        copy = self.home / "copy.sqlite3"
        modified = dict(view["scores"])
        modified["sports_fan"] = (modified["sports_fan"] + 1) % 9
        for field, value in (("scores", modified), ("digest", "0" * 64)):
            with self.subTest(field=field):
                copy.write_bytes(self.path.read_bytes())
                with closing(sqlite3.connect(copy)) as db, db:
                    db.execute(
                        "UPDATE items SET header=? WHERE position=1", (_pack({**view, field: value}),)
                    )
                with self.assertRaisesRegex(ValueError, "journal prefix"):
                    recording.sync_file(self.log, copy)
                self.assertEqual(self.log.path.read_bytes(), original)
                with self.assertLogs(level="WARNING"), closing(self.run_store(copy)) as store:
                    self.assertIsNotNone(store.recording_error)
                self.assertEqual(self.log.path.read_bytes(), original)
        self.assertGreater(recording.sync_file(self.log, self.path), 0)
        self.assertEqual(benchmarks.check(self.log, [self.path])["status"], {"completed": 1})

    def test_completed_duplicate_must_match_the_saved_summary_and_rows(self):
        with closing(self.run_store()) as store:
            self.play(store)
            data = store.get("run", detail=True)
            view = store.one("run", 5)[0]
        original = self.log.path.read_bytes()
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("UPDATE runs SET summary=?", (_pack({"different": 1}),))
        with self.assertRaisesRegex(ValueError, "Completed summary"):
            recording.sync_file(self.log, self.path)
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("UPDATE runs SET summary=?", (_pack(data["summary"]),))
            db.execute(
                "UPDATE items SET header=? WHERE position=5", (_pack({**view, "digest": "0" * 64}),)
            )
        with self.assertRaisesRegex(ValueError, "journal prefix"):
            recording.sync_file(self.log, self.path)
        self.assertEqual(self.log.path.read_bytes(), original)

    def test_restart_checks_the_prefix_once_before_continuing(self):
        pairs = []
        suite.run([list(self.lib.editions.values())], trials=2, sample_size=1, on_pair=pairs.append)
        with closing(self.run_store()) as store:
            store.create("run", self.cfg, self.lib.fingerprint, 10)
            store.state("run", "running", elapsed=0)
            for row in pairs[:3]:
                store.add("run", row, 0.1)
        with patch.object(self.log, "run_prefix", wraps=self.log.run_prefix) as check:
            with closing(self.run_store()) as store:
                self.assertIsNone(store.recording_error)
                self.assertEqual(jobs.Session(self.lib, store, "run").execute()["status"], "completed")
            check.assert_called_once()
        self.assertEqual(benchmarks.check(self.log, [self.path])["journal_totals"]["rounds"], 10)

    def test_completed_status_survives_an_older_backup_or_a_clock_change(self):
        with closing(History(self.path)) as store:
            self.play(store)
            with store.db:
                store.db.execute("UPDATE runs SET status='interrupted', updated='2030-01-01'")
            recording.sync_file(self.log, self.path)
            with store.db:
                store.db.execute("UPDATE runs SET status='completed', updated='2027-01-01'")
            self.assertEqual(recording.sync_file(self.log, self.path), 1)
            with store.db:
                store.db.execute("UPDATE runs SET status='interrupted', updated='2031-01-01'")
            self.assertEqual(recording.sync_file(self.log, self.path), 0)
            self.assertEqual(benchmarks.check(self.log)["status"], {"completed": 1})

    def test_large_import_batches_and_corrupt_prior_job(self):
        with closing(History(self.path)) as store:
            self.play(store, "broken")
            self.play(store, "ok")
            damaged = store.one("broken", 10)[0]
            damaged["scores"]["sports_fan"] = 9
            with store.db:
                store.db.execute(
                    "UPDATE items SET header=? WHERE run_id='broken' AND position=10", (_pack(damaged),)
                )
        with (
            patch.object(recording, "_BATCH_SIZE", 2),
            patch.object(recording, "_IMPORT_LIMIT", 4),
            patch.object(self.log, "add_many", wraps=self.log.add_many) as add,
            self.assertRaisesRegex(ValueError, "Invalid scores"),
        ):
            recording.sync_file(self.log, self.path)
        self.assertEqual(add.call_count, 3)
        self.assertEqual([r["journal_id"] for r in self.rows("run")], ["ok"])
        self.assertEqual(benchmarks.check(self.log)["journal_totals"]["rounds"], 10)

    def test_no_unknown_private_config_or_changed_parameters(self):
        with closing(History(self.path)) as store:
            store.create("run", {**self.cfg, "private": "sensitive"}, self.lib.fingerprint, 10)
            with self.assertRaisesRegex(ValueError, "Unsupported"):
                recording.sync_file(self.log, self.path)
            self.assertFalse(self.log.path.exists())
            with store.db:
                store.db.execute("UPDATE runs SET config=?", (json.dumps(self.cfg),))
            recording.sync_file(self.log, self.path)
            with store.db:
                store.db.execute("UPDATE runs SET config=?", (json.dumps({**self.cfg, "seed": 73}),))
            with self.assertRaisesRegex(ValueError, "settings changed"):
                recording.sync_file(self.log, self.path)
