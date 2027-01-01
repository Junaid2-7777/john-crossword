"""Exercise the maintainer's private checkpoints and portable public output."""

import contextlib
import io
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch

from engine import history, jobs
from engine.history import History
from tests.test_history import FixtureLibrary
from tools import release


class ReleaseTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(contextlib.redirect_stdout(io.StringIO()))
        self.library = FixtureLibrary()
        self.library.data = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.store = self.enterContext(contextlib.closing(History(":memory:")))
        self.spec = jobs.configure({"trials": 2, "sample_size": 1}, self.library)
        self.key = "sample"
        self.ref = "ref-sample"

    def run_local(self):
        return release.run_job(self.library, self.store, self.key, self.spec, progress=None)

    def test_practice_schedule_requires_both_fixed_blocks(self):
        with self.assertRaisesRegex(ValueError, "ten practice dates"):
            release.practice(self.library, "full")

    def test_completed_run_is_read_only_on_restart(self):
        data = self.run_local()
        self.assertEqual(data["status"], "completed")
        with patch.object(jobs, "Session", side_effect=AssertionError("reran")):
            self.assertEqual(self.run_local(), data)
        with self.assertRaisesRegex(ValueError, "Incompatible"):
            release.ensure_job(self.library, self.store, self.key, {**self.spec, "seed": 1})
        self.library.fingerprint = "changed"
        with self.assertRaisesRegex(ValueError, "Incompatible"):
            self.run_local()

    def test_export_rechecks_every_record_and_imports_both_versions(self):
        self.run_local()
        for threshold, version in ((20, 1), (10, 2)):
            with self.subTest(format=version), patch.object(history, "PACK_AT", threshold):
                key = self.ref + "-" + str(version)
                pkg = release.package_job(self.library, self.store, self.key, key)
                self.assertEqual(pkg["format"], version)
                self.assertEqual(jobs.read_bundle(self.library, key), pkg)
                release.check_replays(self.library, pkg, positions=range(1, 11))
                release._publish_data(self.library, pkg)
                self.assertEqual(len(jobs.references(self.library)), version)
                before = deepcopy(pkg)
                pkg["meta"]["summary"]["unique_plays"] += 1
                pkg["digest"] = history.reference_digest(pkg)
                with self.assertRaisesRegex(ValueError, "Inconsistent"):
                    release._check_suite(self.store, self.key, pkg)
                with self.assertRaises(FileExistsError):
                    release._publish_data(self.library, pkg)
                self.assertEqual(jobs.read_bundle(self.library, key), before)

    def test_incomplete_publish_recovers_only_if_the_existing_bytes_match(self):
        self.run_local()
        package = jobs.bundle(self.store, self.key, self.ref)
        target = self.library.data / "results" / (self.ref + ".json.gz")
        target.parent.mkdir()
        target.write_bytes(b"partial")
        with self.assertRaises(FileExistsError):
            release._publish_data(self.library, package)
        self.assertEqual(target.read_bytes(), b"partial")
        self.assertFalse(jobs.references(self.library))
        jobs.write_bundle(target, package)
        release._publish_data(self.library, package)
        self.assertEqual(jobs.read_bundle(self.library, self.ref), package)

    def test_mismatched_metadata_or_header_cannot_replace_the_index(self):
        self.run_local()
        package = jobs.bundle(self.store, self.key, self.ref)
        package["items"][2]["attempts"] += 1
        package["digest"] = history.reference_digest(package)
        with self.assertRaisesRegex(ValueError, "header"):
            release._check_suite(self.store, self.key, package)
        self.library.fingerprint = "other"
        with self.assertRaisesRegex(ValueError, "current engine"):
            release._publish_data(self.library, package)
        self.assertFalse(jobs.references(self.library))
