"""Historical ledger checks with fresh temporary repositories. Never touch the project index."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from unittest.mock import patch

from engine.ledger import Ledger
from tools import benchmarks
from tools.benchmark_versions import verify_versions


class RetainedSnapshots(unittest.TestCase):
    def test_only_whole_events_at_or_before_the_request_including_during_append(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        log = Ledger(root / "benchmarks.json")
        log.add("a", "verification", {"label": "first"})
        original = log.path.read_bytes()
        log.add("b", "verification", {"label": "next"})
        second = log.path.stat().st_size
        with self.assertRaisesRegex(ValueError, "retained event"):
            log.prefix_snapshots([len(original) - 1], 2)
        with self.assertRaisesRegex(ValueError, "retained event"):
            log.prefix_snapshots([second], 1)
        with self.assertRaisesRegex(ValueError, "checkpoint"):
            log.prefix_snapshots([], 3)
        count, stream = log.prefix_snapshots([len(original)], 2)[len(original)]
        log.add("c", "verification", {"label": "third"})
        self.assertEqual(count, 1)
        self.assertEqual(b"".join(stream), original)

    def test_an_archive_cannot_silently_use_history_from_its_parent(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        with self.assertRaisesRegex(ValueError, "Git checkout"):
            verify_versions(root, Ledger(root / "benchmarks.json"), 0)


@unittest.skipUnless(shutil.which("git"), "Requires a local Git installation")
class VersionTests(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.root = root / "Example copy"
        self.root.mkdir()
        self.log = Ledger(self.root / "benchmarks.json")
        self.enterContext(
            patch.dict(
                os.environ, {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}, clear=True
            )
        )
        self.git("init", "-q")
        self.git("commit", "-qm", "Before the ledger", "--allow-empty")
        self.log.add("first", "verification", {"label": "árbol", "long": "x" * 70000})
        self.save()
        self.git("commit", "-qm", "No measurements", "--allow-empty")

    def git(self, *args):
        return subprocess.run(
            [
                "git",
                "-c",
                "user.name=Test",
                "-c",
                "user.email=test@example.invalid",
                "-c",
                "core.autocrlf=false",
                "-c",
                "commit.gpgsign=false",
                "-c",
                "core.hooksPath=disabled",
                *args,
            ],
            cwd=self.root,
            check=True,
            capture_output=True,
        ).stdout.strip()

    def save(self):
        self.git("add", "--", "benchmarks.json")
        self.git("commit", "-qm", "Fixture")

    def check(self):
        return verify_versions(self.root, self.log, self.log.check()["events"])

    def test_cli_counts_each_distinct_blob_and_all_uncommitted_events_once(self):
        self.log.add("second", "verification", {"value": 2})
        self.save()
        self.log.add("third", "verification", {"value": 3})
        current = self.log.path.read_bytes()
        with (
            patch.object(benchmarks, "ROOT", self.root),
            patch.object(benchmarks, "Ledger", return_value=self.log),
            redirect_stdout(StringIO()) as output,
        ):
            benchmarks.main(["check", "--git-history"])
        info = json.loads(output.getvalue())["git_history"]
        self.assertEqual(info["first_parent_commits"], 4)
        self.assertEqual(info["versions"], 2)
        self.assertEqual(info["committed_events"], 2)
        self.assertEqual(info["additional_events"], 1)
        self.assertEqual(info["head"], self.git("rev-parse", "HEAD").decode())
        self.assertEqual(self.log.path.read_bytes(), current)

    def test_deletion_followed_by_restoration_is_detected(self):
        self.git("rm", "-q", "--cached", "--", "benchmarks.json")
        self.git("commit", "-qm", "Lost log")
        self.save()
        with self.assertRaisesRegex(ValueError, "Missing benchmarks.json"):
            self.check()

    def test_larger_intermediate_version_with_changed_earlier_bytes_is_detected(self):
        self.log.add("second", "verification", {"value": 2})
        correct = self.log.path.read_bytes()
        self.log.path.write_bytes(correct.replace(b'"value":2', b'"value":9'))
        self.save()
        self.log.path.write_bytes(correct)
        self.log.add("third", "verification", {"value": 3})
        self.save()
        with self.assertRaisesRegex(ValueError, "Earlier benchmark bytes"):
            self.check()

    def test_restoring_an_older_but_valid_snapshot_is_detected(self):
        earlier = self.log.path.read_bytes()
        self.log.add("second", "verification", {"value": 2})
        self.save()
        current = self.log.path.read_bytes()
        self.log.path.write_bytes(earlier)
        self.save()
        self.log.path.write_bytes(current)
        self.save()
        with self.assertRaisesRegex(ValueError, "shrank"):
            self.check()
