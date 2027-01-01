"""SQLite recovery, immutable package import, exact detail replay, and live controls."""

import json
import tempfile
import threading
import unittest
from copy import deepcopy
from pathlib import Path

from engine import jobs, suite
from engine.history import History
from news.edition import digest
from tests.test_suite import _first_block


class FixtureLibrary:
    def __init__(self):
        self.editions = {e.manifest["date"]: e for e in _first_block()}
        self.days = list(self.editions)
        self.blocks = [self.days]
        self.settings = {"layout_limit": 4}
        self.fingerprint = "local-1"

    def identity(self, days):
        return self.fingerprint

    def edition(self, day, budget="full"):
        return self.editions[day]

    def inspect(self, row):
        return row


class HistoryTests(unittest.TestCase):
    def setUp(self):
        self.library = FixtureLibrary()
        self.home = tempfile.TemporaryDirectory()
        self.addCleanup(self.home.cleanup)
        self.path = Path(self.home.name) / "history.sqlite3"
        self.store = History(self.path)
        self.addCleanup(lambda: self.store.close())

    def _create(self, name="test", trials=3, **params):
        config = jobs.configure({"trials": trials, "sample_size": 1, **params}, self.library)
        self.store.create(name, config, self.library.identity(config["days"]), jobs.count(config))
        return config

    def _run(self, key="test", on_progress=None):
        return jobs.Session(self.library, self.store, key, on_progress).execute()

    def test_abrupt_exit_preserves_prefix_without_double_counting(self):
        cfg = self._create()
        full = []
        whole = suite.run(
            [list(self.library.editions.values())], trials=3, sample_size=1, on_pair=full.append
        )
        for row in full[:7]:
            self.store.add("test", row, 0.1)
        self.store.close()
        self.store = History(self.path)
        self.assertEqual(self.store.get("test")["status"], "interrupted")
        result = self._run()
        self.assertEqual((result["done"], result["total"], result["status"]), (15, 15, "completed"))
        actual = self.store.get("test", detail=True)
        self.assertEqual(actual["summary"], json.loads(json.dumps(whole)))
        self.assertEqual(actual["plays"], whole["actual_plays"])
        self.assertEqual(list(self.store.stream("test")), full)
        self.assertEqual(actual["config"], cfg)

    def test_cancel_and_resume_reproduce_the_same_records(self):
        self._create("partial")
        self._create("baseline")

        def stop_at_seven(event):
            if event["status"] == "running" and event["done"] == 7:
                session.action("cancel")

        session = jobs.Session(self.library, self.store, "partial", stop_at_seven)
        first = session.execute()
        self.assertEqual((first["done"], first["status"]), (7, "cancelled"))
        self.assertEqual(self._run("partial")["status"], "completed")
        self.assertEqual(self._run("baseline")["status"], "completed")
        self.assertEqual(list(self.store.stream("baseline")), list(self.store.stream("partial")))

    def test_changed_inputs_are_not_resumed(self):
        self._create()
        self.library.fingerprint = "local-2"
        with self.assertLogs(level="ERROR"):
            result = self._run()
        self.assertEqual(result["status"], "failed")
        self.assertEqual(result["done"], 0)
        self.assertIn("changed", result["error"])

    def test_pause_resume_cancel_with_concurrent_observer(self):
        self._create()
        paused = threading.Event()

        def pause(event):
            if event["status"] == "running" and event["done"] == 2 and not paused.is_set():
                session.action("pause")
            elif event["status"] == "paused":
                paused.set()

        session = jobs.Session(self.library, self.store, "test", pause)
        worker = threading.Thread(target=session.execute, daemon=True)
        worker.start()
        try:
            self.assertTrue(paused.wait(10))
            self.assertEqual(session.live()["status"], "paused")
            self.assertEqual(self.store.get("test")["done"], 2)
            session.action("resume")
            worker.join(timeout=10)
            self.assertEqual(self.store.get("test")["status"], "completed")
        finally:
            if worker.is_alive():
                session.action("close")
                worker.join(timeout=10)

    def test_read_only_reference_requires_checked_reconstruction(self):
        self._create(trials=2)
        self._run()
        ref = jobs.bundle(self.store, "test", "ref-series")
        self.store.install(ref)
        self.store.install(ref)
        self.assertEqual(len(self.store.runs()), 2)
        self.assertIsNone(self.store.one("ref-series", 7)[1])
        local = jobs.resolve(self.library, self.store, "test", 7)
        self.assertEqual(local, jobs.resolve(self.library, self.store, "ref-series", 7))
        self.assertEqual(local["record"]["round"], 2)
        with self.assertRaises(ValueError):
            self.store.state("ref-series", "running", elapsed=0)
        fake = deepcopy(ref)
        fake["items"][6]["scores"]["sports_fan"] = 999
        with self.assertRaises(ValueError):
            self.store.install(fake)
        fake["digest"] = digest({k: v for k, v in fake.items() if k != "digest"})
        self.store.install(fake)
        with self.assertRaisesRegex(ValueError, "disagrees"):
            jobs.resolve(self.library, self.store, "ref-series", 7)

    def test_archive_filters_and_exact_counts(self):
        self._create(trials=1)
        result = self._run()
        self.assertEqual(result["done"], 5)
        self.assertEqual(result["plays"], 24)
        views = self.store.page("test", offset=1, limit=2)
        self.assertEqual([r["position"] for r in views["items"]], [2, 3])
        self.assertEqual(self.store.page("test", turn=2)["total"], 1)
        self.assertEqual(self.store.page("test", outcome="better")["total"], 1)
        self.assertEqual(self.store.page("test", outcome="worse")["total"], 1)
        with self.assertRaises(ValueError):
            self.store.page("test", outcome="bad")
        with self.assertRaises(LookupError):
            jobs.resolve(self.library, self.store, "test", 9)
        with self.assertRaises(ValueError):
            self.store.finish("test", elapsed=0, summary={})

    def test_training_or_practice_seals_do_not_accept_changes(self):
        self._create()
        event = {"puzzle_id": "round-1", "event": "sealed", "choice": {"id": "first"}}
        self.store.seal("test", event)
        self.store.seal("test", event)
        with self.assertRaises(ValueError):
            self.store.seal("test", {**event, "choice": {}})
        done = {"puzzle_id": "round-1", "event": "completed", "result": {"official": True}}
        self.store.seal("test", done)
        self.assertEqual(self.store.staged("test"), [done])
        with self.assertRaises(ValueError):
            self.store.seal("test", {**done, "result": {"changed": True}})

    def test_rejects_bad_arguments_and_protects_holdouts(self):
        for config in (
            {"trials": True},
            {"trials": 0},
            {"trials": 1_000_000},
            {"sample_size": 5},
            {"seed": -2},
            {"seed": 2**60},
            {"kind": "finals"},
            {"kind": "training", "seed": 12},
            {"budget": "anything"},
            {"block": "all-days"},
            {"days": ["2026-12-29"]},
            {"kind": "practice", "day": "2026-12-28"},
        ):
            with self.subTest(config=config), self.assertRaises(ValueError):
                jobs.configure(config, self.library)


if __name__ == "__main__":
    unittest.main()
