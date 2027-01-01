"""Portable checks against synthetic publications with no access to a private journal."""

import gzip
import tempfile
import unittest
from contextlib import closing
from hashlib import sha256
from pathlib import Path

from engine import history, jobs, rate_scores, recording, transfer
from engine.ledger import Ledger
from news.acquire import canonical
from news.edition import digest
from tests.test_history import FixtureLibrary
from tools import benchmarks
from tools.benchmark_coverage import Coverage


class CoverageTests(unittest.TestCase):
    def setUp(self):
        self.home = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.lib = FixtureLibrary()
        self.lib.data = self.home / "data"
        self.folder = self.lib.data / "results"
        self.folder.mkdir(parents=True)
        self.docs = self.home / "docs" / "build"
        self.docs.mkdir(parents=True)
        self.log = Ledger(self.home / "benchmarks.json")
        self.coverage = Coverage(self.lib)

    def _publish(self, package):
        package["digest"] = history.reference_digest(package)
        jobs.write_bundle(self.folder / "ref-invented.json.gz", package)
        meta = package["meta"]
        index = {"id": meta["id"], "identity": meta["identity"], "days": meta["config"]["days"]}
        (self.folder / "index.json").write_bytes(
            canonical({"runs": [{**index, "digest": package["digest"]}]})
        )

    def _example(self):
        cfg = jobs.configure({"trials": 1, "sample_size": 1}, self.lib)
        with closing(
            recording.RecordingHistory(self.home / "private.sqlite3", ledger=self.log)
        ) as store:
            store.create("invented", cfg, self.lib.fingerprint, jobs.count(cfg))
            jobs.Session(self.lib, store, "invented").execute()
            package = jobs.bundle(store, "invented", "ref-invented")
        (self.home / "private.sqlite3").unlink()
        self._publish(package)
        return package

    def test_complete_archive_needs_no_database_and_cannot_be_substituted(self):
        package = self._example()
        result = benchmarks.check(self.log, archives=self.lib)
        self.assertEqual(result["published"], {"archives": {"ref-invented": 5}, "reports": []})
        self.assertEqual(result["matched_journals"], 0)
        row = package["items"][0]
        row["digest"] = "0" * 64
        self._publish(package)
        with self.assertRaisesRegex(ValueError, "fingerprints differ"):
            benchmarks.check(self.log, archives=self.lib)

    def test_wrong_schedule_summary_and_unrecorded_publication(self):
        with self.assertRaisesRegex(ValueError, "No published"):
            self.coverage.finish()
        package = self._example()
        with self.assertRaisesRegex(ValueError, "Missing original"):
            self.coverage.finish()
        package["meta"]["summary"]["marker"] = 1
        self._publish(package)
        with self.assertRaisesRegex(ValueError, "summary differs"):
            benchmarks.check(self.log, archives=self.lib)

    def test_only_original_measurements_count_for_reports(self):
        self._example()
        path = self.docs / "invented.json"
        report = {"data": 12}
        path.write_bytes(canonical(report))
        self.log.add("verification", "verification", {"report_digest": digest(report)})
        with self.assertRaisesRegex(ValueError, "No original benchmark"):
            benchmarks.check(self.log, archives=self.lib)
        self.log.add("measurement", "study", {"report_digest": digest(report)})
        old = self.docs / "old.json"
        old.write_bytes(b'{\r\n"score": 1\r\n}\r\n')
        source = {
            "path": "docs/build/old.json",
            "sha256": sha256(old.read_bytes().replace(b"\r\n", b"\n")).hexdigest(),
        }
        self.log.add("old", "evidence", {"source": source})
        self.assertEqual(
            benchmarks.check(self.log, archives=self.lib)["published"]["reports"],
            ["invented.json", "old.json"],
        )
        old.write_bytes(canonical({"score": 2}))
        with self.assertRaisesRegex(ValueError, "old.json"):
            benchmarks.check(self.log, archives=self.lib)

    def test_standalone_scores_must_match_all_written_chunks(self):
        base = {"mode": "write", "token": "a" * 64}
        rows = [[2, "a"], [3, "b"]]
        table = b"".join(canonical(row) + b"\n" for row in rows)
        archive = self.docs / rate_scores.TABLE
        archive.write_bytes(gzip.compress(table))
        for tool, name, report in (
            ("rate_study", rate_scores.REPORT, {"table_digest": sha256(table).hexdigest()}),
            ("transfer_study", transfer.REPORT, {"rows": rows}),
        ):
            path = self.docs / name
            path.write_bytes(canonical(report))
            self.coverage.visit({"event": "study", "data": {"report_digest": digest(report)}})
            for row in rows:
                with self.assertRaisesRegex(ValueError, "checkpoints"):
                    self.coverage._report(path)
                data = {"rows": [row]} if tool == "rate_study" else {"row": row}
                self.coverage.visit({"event": "study-progress", "data": {**base, "tool": tool, **data}})
            self.coverage._report(path)
        archive.write_bytes(gzip.compress(table[:-1]))
        with self.assertRaisesRegex(ValueError, "Rate-study scores"):
            self.coverage._report(self.docs / rate_scores.REPORT)
