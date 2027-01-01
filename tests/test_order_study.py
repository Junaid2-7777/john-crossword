"""Only invented editions. Check order replay, interrupted exports, archives and aggregation."""

import gzip
import json
import tempfile
import unittest
from contextlib import closing
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch

from engine import history, jobs, order_effect, rate_scores
from engine.ledger import Ledger
from news.acquire import canonical
from news.edition import digest
from tests.test_history import FixtureLibrary
from tools import benchmark_coverage, benchmark_study, order_counts, order_study, order_table


class OrderStudyTests(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.lib = FixtureLibrary()
        self.lib.data = root / "data"
        self.docs = root / "docs" / "build"
        self.docs.mkdir(parents=True)
        self.archive = self.docs / order_table.TABLE
        self.ledger = Ledger(root / "benchmarks.json")
        self.enterContext(patch.object(benchmark_study, "_ledger", return_value=self.ledger))
        self.db = self.enterContext(closing(history.History(":memory:")))
        cfg = jobs.configure({"trials": 2, "sample_size": 3, "seed": 42}, self.lib)
        self.db.create("original", cfg, self.lib.fingerprint, jobs.count(cfg))
        job = jobs.Session(self.lib, self.db, "original").execute()
        self.assertEqual(job["status"], "completed")
        self.package = jobs.bundle(self.db, "original", rate_scores.RUN)
        self.source = {"config": cfg, "bundle_digest": self.package["digest"]}
        self.headers = list(history.reference_headers(self.package))

    def compute(self, *, write=True, replay=False):
        flags = {"write": write, "check": not write, "replay": replay}
        with benchmark_study.StudyLog("order_study", flags, enabled=True) as log:
            log.result, raw = order_study._compute(
                self.lib,
                self.package,
                self.source,
                log,
                write=write,
                replay=replay,
                path=self.archive,
                progress=lambda line: None,
            )
            return log.result, raw

    def test_endpoints_and_recount_without_replaying_any_original_guess(self):
        with patch.object(order_effect, "analyze", wraps=order_effect.analyze) as probe:
            report, raw = self.compute()
        self.assertEqual(report["pairs"], 8)
        self.assertEqual(report["distinct_boards"] * 3, probe.call_count)
        self.assertEqual(report["replayed_plays"], self.package["meta"]["plays"])
        catalogue = self.ledger.overview()
        self.assertEqual(catalogue["totals"]["plays"], 0)
        events = self.ledger.timeline(catalogue["items"][0]["first"])["items"]
        self.assertEqual(events[-2]["plays"], report["replayed_plays"])
        self.assertEqual(events[-2]["attempts"], report["replayed_attempts"])
        for side, key in [("learning", "scores"), ("fixed", "control_scores")]:
            outcomes = [list(h[key].values()) for h in self.headers if h["round"] > 1]
            line = report["overall"][side]
            self.assertEqual(line["actual_hits"], sum(sum(s) for s in outcomes))
            self.assertEqual(line["actual_joint"], sum(all(5 <= n <= 6 for n in s) for s in outcomes))
            self.assertEqual(
                line["actual_distance_sum"], sum(max(0, 5 - n, n - 6) for s in outcomes for n in s)
            )
        self.archive.write_bytes(gzip.compress(raw))
        with patch.object(order_study, "_reconstruct", side_effect=AssertionError):
            self.assertEqual(self.compute(write=False), (report, raw))
        self.assertEqual(self.compute(write=False, replay=True), (report, raw))
        self.assertIn("40,320", order_counts.markdown(report))

    def test_resume_records_only_new_trials_and_audit_matches_the_table(self):
        publish = benchmark_study.StudyLog.order_batch

        def interrupt(log, token, done, *args):
            if done == 2:
                raise OSError("Interrupted")
            return publish(log, token, done, *args)

        with (
            patch.object(benchmark_study.StudyLog, "order_batch", interrupt),
            self.assertRaises(OSError),
        ):
            self.compute()
        with patch.object(order_study, "_reconstruct", wraps=order_study._reconstruct) as replay:
            report, raw = self.compute()
            self.assertEqual(replay.call_count, 1)
            self.assertEqual(replay.call_args.args[1], 1)
        with patch.object(order_study, "_reconstruct", side_effect=AssertionError):
            self.assertEqual(self.compute(), (report, raw))
        coverage = benchmark_coverage.Coverage(self.lib)
        self.ledger.check(coverage.visit)
        path = self.docs / order_table.REPORT
        path.write_bytes(canonical(report))
        self.archive.write_bytes(gzip.compress(raw))
        coverage._report(path)
        self.archive.write_bytes(gzip.compress(raw[:-1]))
        with self.assertRaisesRegex(ValueError, "Order-study scores"):
            coverage._report(path)
        with self.assertRaises(ValueError):
            self.compute(write=False)

    def test_public_index_recounts_the_matching_original_table_without_play(self):
        report, raw = self.compute()
        self.archive.write_bytes(gzip.compress(raw))

        def recount(report):
            order_study.verify_table(self.lib, self.source, self.package, report)

        with (
            patch.object(order_study, "_reconstruct", side_effect=AssertionError),
            patch.object(order_study, "_fingerprint", side_effect=AssertionError),
        ):
            recount(report)
            altered = deepcopy(report)
            altered["overall"]["learning"]["order_dependent"] += 1
            altered.pop("digest")
            altered["digest"] = digest(altered)
            with self.assertRaisesRegex(ValueError, "Order study differs"):
                recount(altered)
            self.archive.write_bytes(gzip.compress(raw.replace(b"\n", b"\r\n")))
            with self.assertRaisesRegex(ValueError, "canonical"):
                recount(report)
            self.archive.unlink()
            with self.assertRaises(FileNotFoundError):
                recount(report)

    def test_counterfeits_are_rejected_before_counting(self):
        _, raw = self.compute()
        first = json.loads(raw.splitlines()[0])
        self.assertEqual(first[0], 1)
        self.assertTrue(first[3])
        for name in ["sequence", "seal", "reference", "identity", "date", "counts", "stop", "extra"]:
            row = deepcopy(first)
            record = row[3][0]
            if name == "sequence":
                row[0] = 2
            elif name == "seal":
                row[1] = digest("another trial")
            elif name == "reference":
                row[2][0][0] = len(row[3]) + 1
            elif name == "identity":
                record[1] = digest("unrelated board")
            elif name == "date":
                record[0] = "2026-12-15"
            elif name == "counts":
                record[5][0][2][0] += 1
            elif name == "stop":
                record[4][0] = 2
            elif name == "extra":
                row[3].append(record)
            with self.subTest(name=name), self.assertRaises(ValueError):
                order_table.Table().add(row, self.headers[:5])

    def test_a_bad_progress_record_cannot_be_imported_or_replaced(self):
        receipt = {
            "tool": "order_study",
            "token": "a" * 64,
            "mode": "write",
            "done": 2,
            "total": 2,
            "rows": [[1]],
        }
        self.ledger.add("test", "study-progress", receipt)
        before = self.ledger.path.read_bytes()
        with self.assertRaisesRegex(ValueError, "checkpoint"):
            order_study._prefix(self.ledger, receipt["token"], 2)
        self.assertEqual(self.ledger.path.read_bytes(), before)
        with benchmark_study.StudyLog("order_study", {"write": True}, enabled=True) as log:
            with self.assertRaises(ValueError):
                log.order_batch("b" * 64, 1, 2, 1, 8, [[1, "secret", [], []]])
            log.result = {}
        self.assertNotIn(b"secret", self.ledger.path.read_bytes())
