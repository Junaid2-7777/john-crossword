"""Read-only proof checks from the terminal and the local dashboard."""

from __future__ import annotations

import json
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

from engine import brief, delivery, jobs, server, verification
from engine.ledger import Ledger
from engine.library import Library
from engine.recording import RecordingHistory
from tools import protocol


class VerificationTest(unittest.TestCase):
    def setUp(self):
        home = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.log = Ledger(home / "benchmarks.json")
        self.lib = Library(home)
        self.store = RecordingHistory(home / "journal", ledger=self.log)
        self.app = server.App(self.lib, self.store)
        self.addCleanup(self.app.close)
        self.app.included = {"ref-" + key for key in brief.KINDS}

    def _state(self):
        return json.loads(self.app.get("/api/verification", {}).body)

    def _finish(self):
        thread = self.app.verification._thread
        thread.join(timeout=6)
        self.assertFalse(thread.is_alive())
        return self._state()

    def _logged(self):
        return self.log.inspect(1, 10)

    def _verify(self, library, *, progress, on_checked):
        receipts = {}
        for i, key in enumerate(brief.KINDS, 1):
            proof = {"digest": str(i), "replayed_plays": 3, "wire_checks": 1, "attempts": i + 10}
            on_checked(key, proof)
            receipts[key] = proof
        return receipts

    def test_can_check_twice_with_no_new_experiment(self):
        self.assertEqual(self._state()["status"], "idle")
        with (
            patch.object(delivery, "verify", side_effect=self._verify) as verify,
            patch.object(protocol, "verify_delivery", return_value="settings"),
            patch.object(brief, "verify", return_value="page"),
        ):
            for _ in range(2):
                self.assertEqual(self.app.post("/api/verification", {}).status, 202)
                result = self._finish()
                self.assertEqual(result["status"], "passed")
                self.assertEqual(tuple(i["step"] for i in result["completed"]), verification.STEPS)
                self.assertEqual(result["completed"][0]["attempts"], 11)
                self.assertIsNotNone(result["finished"])
            self.assertIsNot(verify.call_args.args[0], self.lib)
        self.assertEqual(self.store.runs(), [])
        self.assertIsNone(self.app.manager.live())
        self.assertEqual(
            [e["event"] for e in self._logged()], ["verification-start", "verification"] * 2
        )
        self.assertEqual(self.log.check()["runs"], 0)

    def test_rejects_missing_inputs_an_active_worker_and_custom_options(self):
        with self.assertRaises(ValueError):
            self.app.post("/api/verification", {"day": "pick a date"})
        with (
            patch.object(self.app.manager, "live", return_value={"status": "paused"}),
            self.assertRaises(jobs.Busy),
        ):
            self.app.post("/api/verification", {})
        self.app.included.remove("ref-audit")
        with self.assertRaises(LookupError):
            self.app.post("/api/verification", {})
        self.assertEqual(self._state()["status"], "idle")

    def test_prevents_overlapping_jobs_and_stops_safely(self):
        started, release = threading.Event(), threading.Event()

        def wait_for_check(*args, **kwargs):
            started.set()
            self.assertTrue(release.wait(5))
            return self._verify(*args, **kwargs)

        with patch.object(delivery, "verify", side_effect=wait_for_check):
            self.app.post("/api/verification", {})
            try:
                self.assertTrue(started.wait(4))
                self.assertEqual(self._state()["status"], "running")
                for path in ("/api/runs", "/api/verification", "/api/runs/my-test/resume"):
                    with self.subTest(path=path), self.assertRaises(jobs.Busy):
                        self.app.post(path, {})
                closer = threading.Thread(target=self.app.verification.close)
                with patch.object(
                    self.app.verification._thread, "join", wraps=self.app.verification._thread.join
                ) as wait:
                    closer.start()
                    for _ in range(100):
                        if wait.called:
                            break
                        threading.Event().wait(0.01)
                    self.assertTrue(wait.called)
            finally:
                release.set()
            closer.join(4)
            self.assertFalse(closer.is_alive())
        self.assertEqual(self._finish()["status"], "stopped")

    def test_failed_receipt_stops_before_the_page_and_redacts_the_log(self):
        with (
            patch.object(delivery, "verify", side_effect=self._verify),
            patch.object(protocol, "verify_delivery", side_effect=ValueError("private error detail")),
            patch.object(brief, "verify") as page,
            self.assertLogs(level="ERROR"),
        ):
            self.app.post("/api/verification", {})
            result = self._finish()
            page.assert_not_called()
        self.assertEqual(result["status"], "failed")
        self.assertEqual(len(result["completed"]), 3)
        self.assertIn("private error detail", result["error"])
        self.assertNotIn("private error detail", self.log.path.read_text(encoding="utf8"))
        self.assertEqual(self._logged()[-1]["event"], "verification-failed")

    def test_missing_or_reordered_steps_cannot_pass(self):
        def reordered(library, **opts):
            opts["on_checked"]("finals", {"digest": "out of order"})

        for fake in (reordered, lambda *args, **kwargs: None):
            with (
                patch.object(verification, "check_release", side_effect=fake),
                self.assertLogs(level="ERROR"),
            ):
                self.app.post("/api/verification", {})
                self.assertEqual(self._finish()["status"], "failed")
