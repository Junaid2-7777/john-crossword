"""Reproduce synthetic choices, their compact scores, interrupted writes and safe lookup."""

import contextlib
import json
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path
from unittest.mock import Mock, patch

from engine import decision, delivery, history, jobs, rate_scores, studies
from engine.edition import Edition
from engine.ledger import Ledger
from news.acquire import canonical
from news.edition import digest
from solver.referee import PERSONAS
from tests.test_history import FixtureLibrary
from tools import benchmark_study, rate_study


class RateStudyTests(unittest.TestCase):
    def setUp(self):
        self.home = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.docs = self.home / "docs" / "build"
        self.ledger = Ledger(self.home / "benchmarks.json")
        self.enterContext(patch.object(benchmark_study, "_ledger", return_value=self.ledger))
        lib = self.lib = FixtureLibrary()
        lib.data = self.home / "data"
        lib.code = {"digest": digest("synthetic engine")}
        self.db = self.enterContext(contextlib.closing(history.History(":memory:")))
        config = jobs.configure({"trials": 2, "refresh": 1, "sample_size": 3, "seed": 42}, lib)
        self.db.create("test", config, lib.identity(config["days"]), jobs.count(config))
        jobs.Session(lib, self.db, "test").execute()
        self.package = jobs.bundle(self.db, "test", rate_scores.RUN)
        self.source = {
            "config": config,
            "run": rate_scores.RUN,
            "identity": lib.identity(config["days"]),
            "bundle_digest": self.package["digest"],
            "engine": lib.code["digest"],
        }
        self.run = self.package["meta"]
        self.headers = list(history.reference_headers(self.package))

    def measure(self, *, resume=True):
        with benchmark_study.StudyLog(
            "rate_study", {"write": resume, "check": not resume}, enabled=True
        ) as log:
            report, raw = rate_study._compute(
                self.lib,
                self.source,
                self.package,
                log,
                measure=True,
                resume=resume,
                progress=lambda _: None,
            )
            log.result = report
            return report, raw

    def publish(self, report, raw):
        rate_study._write_table(self.lib, raw)
        delivery.write(self.docs / rate_scores.REPORT, delivery.pretty(report))
        index = {
            "reports": {rate_scores.REPORT: digest(report)},
            "runs": {rate_scores.RUN: self.package["digest"]},
        }
        delivery.write(self.docs / studies.INDEX, delivery.pretty({**index, "digest": digest(index)}))
        reference = {"id": rate_scores.RUN, "digest": self.package["digest"]}
        delivery.write(self.lib.data / "results" / "index.json", canonical({"runs": [reference]}))

    def test_all_choices_sealed_before_play_and_one_execution_per_distinct_board(self):
        seen = []
        original, choose = Edition.play, decision.switches

        def before(edition, state, **kw):
            rows = choose(edition, state, **kw)
            seen.append(("switches", len(rows), state["round"]))
            return rows

        def play(edition, choice, **kwargs):
            seen.append(("play", choice["id"], kwargs["puzzle_id"]))
            return original(edition, choice, **kwargs)

        with patch.object(Edition, "play", play), patch.object(decision, "switches", before):
            report, raw = self.measure()
        rows = [json.loads(line) for line in raw.splitlines()]
        self.assertEqual([r[0] for r in rows], [2, 3, 4, 5, 7, 8, 9, 10])
        self.assertEqual(len([e for e in seen if e[0] == "play"]) * 3, report["actual_plays"])
        self.assertEqual(sum(len(r[3]) * 3 for r in rows) + 6, report["actual_plays"])
        for i, event in enumerate(seen):
            if event[0] == "switches":
                self.assertEqual(event[1], 32)
                self.assertIn(seen[i + 1][2], [f"practice-{j}-{event[2] + 1}" for j in (1, 2)])
        self.assertEqual(report["replayed_attempts"], self.run["attempts"])
        self.assertEqual(report["replayed_plays"], self.run["plays"])
        self.assertEqual(report["overall"]["decisions"], 8)
        self.assertEqual(len(report["overall"]["masks"]), 32)
        self.assertEqual(report["actual_plays"], self.run["plays"] + report["added_plays"])
        self.assertEqual(report["actual_attempts"], self.run["attempts"] + report["added_attempts"])
        self.publish(report, raw)
        with patch.object(Edition, "play", side_effect=AssertionError("No new plays in a recount")):
            rate_study.verify_table(self.lib, self.source, self.package, report)
            changed = deepcopy(report)
            changed["overall"]["masks"][9]["distance"] += 1
            with self.assertRaisesRegex(ValueError, "differs"):
                rate_study.verify_table(self.lib, self.source, self.package, changed)
            with self.assertRaisesRegex(ValueError, "overwrite"):
                rate_study._write_table(self.lib, raw[:-1])

    def test_stop_recover_and_independent_replay(self):
        original = rate_study._trial
        visited = []

        def stop(books, trial, *args):
            visited.append(trial)
            if trial:
                raise InterruptedError("not for publication")
            return original(books, trial, *args)

        with patch.object(rate_study, "_trial", side_effect=stop), self.assertRaises(InterruptedError):
            self.measure()
        self.assertEqual(visited, [0, 1])
        with patch.object(rate_study, "_trial", wraps=original) as run:
            result = self.measure()
            self.assertEqual([c.args[1] for c in run.call_args_list], [1])
        with patch.object(Edition, "play", side_effect=AssertionError("already complete")):
            self.assertEqual(self.measure(), result)
        self.assertEqual(result, self.measure(resume=False))
        events = json.loads(self.ledger.path.read_bytes())["events"]
        checkpoints = [e["data"] for e in events if e["event"] == "study-progress"]
        self.assertEqual([e["done"] for e in checkpoints], [1, 2])
        self.assertEqual(sum(len(e["rows"]) for e in checkpoints), 8)
        self.assertNotIn("not for publication", str(events))
        self.assertEqual(events[-1]["event"], "verification")
        self.assertFalse(rate_study._resume(self.ledger, "unrelated", 2))

    def test_no_reuse_on_damaged_position_endpoints_or_broken_prefix(self):
        _, raw = self.measure()
        first = json.loads(raw.splitlines()[0])
        rate_scores.endpoints(self.headers[1], first)
        for key in ("position", "gave_up", "plays", "attempts", "skipped", "early_stops"):
            with self.subTest(key=key), self.assertRaises(ValueError):
                rate_scores.endpoints({**self.headers[1], key: self.headers[1][key] + 1}, first)
        with self.assertRaisesRegex(ValueError, "Nonconsecutive"):
            self.ledger.add(
                "extra",
                "study-progress",
                {
                    "tool": "rate_study",
                    "mode": "write",
                    "token": rate_study._token(self.source),
                    "rows": [first] * 4,
                    "done": 1,
                    "total": 2,
                },
            )
            self.measure()
        copied = deepcopy(self.headers[:5])
        copied[3]["digest"] = "f" * 64
        config = self.source["config"]
        with self.assertRaisesRegex(ValueError, "did not reproduce"):
            rate_study._trial(rate_study._books(self.lib, config, 0, {}), 0, copied, config)

    def test_match_each_setting_to_the_originating_header_and_exact_32_choices(self):
        report, raw = self.measure()
        header = self.headers[7]
        picks = decision.inspect(self.lib, self.db, "test", 8)["picks"]

        def lookup():
            return rate_scores.lookup(self.lib, self.run, header, picks)

        self.assertIsNone(lookup())
        self.publish(report, raw)
        details = lookup()
        self.db.install(self.package)
        self.assertEqual(decision.inspect(self.lib, self.db, rate_scores.RUN, 8)["measured"], details)
        self.assertEqual(details["scores"][0], header["control_scores"])
        self.assertEqual(details["scores"][-1], header["scores"])
        self.assertEqual(len(details["scores"]), 32)
        self.assertEqual(set(details["scores"][0]), set(PERSONAS))
        self.assertIsNone(rate_scores.lookup(self.lib, self.db.get("test"), header, picks))
        altered = deepcopy(picks)
        altered[2]["id"] = digest("another choice")
        self.assertIsNone(rate_scores.lookup(self.lib, self.run, header, altered))
        self.assertIsNone(rate_scores.lookup(self.lib, self.run, {**header, "digest": digest(1)}, picks))
        with patch.object(jobs, "references", return_value={}):
            self.assertIsNone(lookup())
        rate_scores.table_path(self.lib).write_bytes(b"broken")
        self.assertIsNone(lookup())

    def test_no_incomplete_or_unrelated_checkpoints(self):
        ledger = Mock()
        with patch.object(benchmark_study, "_ledger", return_value=ledger):
            with benchmark_study.StudyLog("rate_study", {"check": True}, enabled=True) as log:
                with self.assertRaises(ValueError):
                    log.rate_batch("f" * 64, 1, 2, 3, 24, [])
                log.result = {}
            with benchmark_study.StudyLog("rate_study", {"write": True}, enabled=True) as log:
                with self.assertRaises(ValueError):
                    log.rate_batch("f" * 64, 1, 2, 3, 24, [[2, "secret", [0] * 32, []]])
                log.result = {}
        self.assertNotIn("secret", str(ledger.add.call_args_list))
