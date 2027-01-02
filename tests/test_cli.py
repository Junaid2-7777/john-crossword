"""Test the public launcher, verification gate and recovery message without live news."""

import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from engine import brief, cli, delivery, jobs, local
from tests.test_history import FixtureLibrary
from tools import protocol


class CommandTests(unittest.TestCase):
    def setUp(self):
        self.output = self.enterContext(contextlib.redirect_stdout(io.StringIO()))
        self.error = self.enterContext(contextlib.redirect_stderr(io.StringIO()))
        self.tmp = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch("engine.ledger.DEFAULT", self.tmp / "benchmarks.json"))

    def test_one_command_opens_one_browser_and_can_run_headless(self):
        with patch.object(local, "serve") as serve:
            self.assertEqual(cli.main([]), 0)
            serve.assert_called_once_with(local.DEFAULT_HOME, port=None, browser=True)
            self.assertEqual(cli.main(["--home", str(self.tmp), "--port", "0", "--no-browser"]), 0)
            serve.assert_called_with(self.tmp, port=0, browser=False)

    def test_practice_options_never_change_locked_training(self):
        args = cli.parser().parse_args(
            [
                "benchmark",
                "--trials",
                "100000",
                "--seed",
                "350",
                "--refresh",
                "0",
                "--sample",
                "4",
                "--budget",
                "100",
            ]
        )
        spec = cli.specification(args)
        self.assertEqual(
            spec,
            {
                "kind": "suite",
                "trials": 100000,
                "budget": "100",
                "seed": 350,
                "refresh": 0,
                "block": "all",
                "sample_size": 4,
            },
        )
        config = jobs.configure(spec, FixtureLibrary())
        self.assertEqual(jobs.count(config), 500_000)
        for field in (0, -1, 100001):
            with self.subTest(value=field), self.assertRaises(ValueError):
                jobs.configure({**spec, "trials": field}, FixtureLibrary())
        self.assertEqual(cli.specification(cli.parser().parse_args(["train"])), {"kind": "training"})
        with self.assertRaises(SystemExit):
            cli.parser().parse_args(["train", "--seed", "4"])

    def test_standalone_benchmark_exports_the_completed_journal_summary(self):
        folder = self.tmp / "saved reports"
        with patch.object(cli, "Library", return_value=FixtureLibrary()):
            status = cli.main(
                [
                    "--home",
                    str(self.tmp),
                    "benchmark",
                    "--trials",
                    "1",
                    "--sample",
                    "1",
                    "--out",
                    str(folder),
                ]
            )
        self.assertEqual(status, 0, self.error.getvalue())
        saved = json.loads((folder / "summary.json").read_bytes())
        self.assertEqual(saved["status"], "completed")
        self.assertEqual(saved["summary"]["pairs"], 5)
        self.assertEqual(saved["plays"], saved["summary"]["actual_plays"])
        self.assertIn(str(folder.resolve()), self.output.getvalue())

    def test_verify_checks_the_registration_and_fails_closed(self):
        receipts = {"training": {}, "audit": {}, "finals": {}}
        with (
            patch.object(cli, "Library", return_value="test library"),
            patch.object(delivery, "verify", return_value=receipts) as verify,
            patch.object(protocol, "verify_delivery", return_value="registration digest") as check,
            patch.object(brief, "verify", return_value="verified page") as page,
        ):
            self.assertEqual(cli.main(["verify"]), 0)
            self.assertIn("registration digest", self.output.getvalue())
            check.assert_called_once_with("test library", receipts)
            self.assertIn("verified page", self.output.getvalue())
            page.assert_called_once_with(cli.ROOT, "registration digest", receipts)
            page.side_effect = ValueError("wrong PDF")
            self.assertEqual(cli.main(["verify"]), 1)
            self.assertIn("wrong PDF", self.error.getvalue())
            check.side_effect = ValueError("changed evidence")
            self.assertEqual(cli.main(["verify"]), 1)
            self.assertIn("changed evidence", self.error.getvalue())
            verify.side_effect = FileNotFoundError("missing result")
            self.assertEqual(cli.main(["verify"]), 1)
            self.assertEqual(check.call_count, 3)
            self.assertIn("missing result", self.error.getvalue())

    def test_interruption_recovers_the_same_journal_and_output(self):
        key = "run-bcdabcdabcdef123"
        args = cli.parser().parse_args(
            ["--home", "journal folder", "benchmark", "--out", "saved reports"]
        )
        interrupt = Mock()
        with self.assertRaises(KeyboardInterrupt):
            cli._watch(key, Mock(side_effect=KeyboardInterrupt), Mock(), interrupt, args)
        interrupt.assert_called_once_with()
        expected = f"python run.py --home 'journal folder' resume {key} --out 'saved reports'"
        self.assertIn(expected, self.output.getvalue())
        resume = cli.parser().parse_args(["resume", key])
        self.assertIsNone(cli.specification(resume))
        self.assertEqual(cli._resume_hint(key, resume), f"python run.py resume {key}")
        with self.assertRaisesRegex(ValueError, "local run ID"):
            cli.specification(cli.parser().parse_args(["resume", "ref-training"]))
