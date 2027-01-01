"""An interruption or retry must never discard an existing benchmark."""

from __future__ import annotations

import errno
import json
import subprocess
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

from engine import ledger

ROOT = Path(__file__).resolve().parents[1]


class LedgerTest(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.path = self.root / "benchmarks.json"
        self.log = ledger.Ledger(self.path)

    def read(self):
        return json.loads(self.path.read_bytes())["events"]

    @unittest.skipUnless(sys.platform == "win32", "Windows CRT file locking")
    def test_long_audit_contention_retries_before_appending_exactly_once(self):
        timeout = OSError(errno.EDEADLK, "lock held by another process")
        with patch("msvcrt.locking", side_effect=[timeout, timeout, None]) as lock:
            self.assertTrue(self.log.add("retry", "study", {"count": 3}))
            self.assertEqual(lock.call_count, 3)
        self.assertEqual([event["key"] for event in self.read()], ["retry"])
        saved = self.path.read_bytes()
        for error, expected in [(timeout, 12), (OSError(errno.EBADF, "invalid descriptor"), 1)]:
            with patch("msvcrt.locking", side_effect=error) as lock, self.assertRaises(OSError):
                self.log.add("never", "study", {})
            self.assertEqual(lock.call_count, expected)
            self.assertEqual(self.path.read_bytes(), saved)

    def test_preserves_existing_bytes_retry_and_conflicting_batch(self):
        self.assertTrue(self.log.add("a", "study", {"name": "old •", "score": 5}))
        first = self.path.read_bytes()
        self.assertFalse(self.log.add("a", "study", {"score": 5, "name": "old •"}))
        self.assertEqual(first, self.path.read_bytes())
        with self.assertRaisesRegex(ValueError, "different"):
            self.log.add_many([("b", "check", {}), ("a", "study", {"score": 6})])
        self.assertEqual(first, self.path.read_bytes())
        self.assertEqual(self.log.add_many([("b", "check", {}), ("b", "check", {})]), 1)
        self.assertTrue(self.path.read_bytes().startswith(first.removesuffix(ledger._END)))
        a, b = self.read()
        self.assertEqual(a["digest"], b["previous"])
        self.assertEqual(b["digest"], ledger.Ledger(self.path).check()["digest"])
        self.assertEqual(self.log.inspect(1, 2), [a, b])
        self.assertEqual(self.log.inspect(2), [b])
        self.assertEqual(self.log.inspect(3), [])

    def test_invalid_values_leave_file_unchanged(self):
        self.log.check()
        old = self.path.read_bytes()
        for args in [
            ("x", "study", {"n": float("nan")}),
            ("", "study", {}),
            ("x", "", {}),
            ("x", "state", {}),
            ("x", "state", {"run": None}),
        ]:
            with self.subTest(args=args), self.assertRaises(ValueError):
                self.log.add(*args)
            self.assertEqual(old, self.path.read_bytes())

    def test_snapshot_describes_exact_prefix_while_other_writers_append(self):
        self.log.add("a", "example", {"large": "x" * 130_000})
        old = self.path.read_bytes()
        download = self.log.snapshot()
        start = next(download)
        ledger.Ledger(self.path).add("b", "example", {"ok": True})
        self.assertEqual(start + b"".join(download), old)
        self.assertEqual(b"".join(self.log.snapshot()), self.path.read_bytes())
        self.assertEqual(self.log.inspect(2)[0]["key"], "b")

    def test_verified_bytes_match_whole_object_encoder_including_nested_fields(self):
        data = {
            "data": {"digest": "literal", "recorded_at": True},
            "scores": [[], [None, 1.125, 0, -5, "a\nb", "दैनिक", "🌐", ',"digest":"x"']],
        }
        event = 'probe,"data":{}'
        self.log.add("prefix", event, data)
        row = self.read()[0]
        signed = {k: v for k, v in row.items() if k != "digest"}
        self.assertEqual(row["digest"], ledger._sha(ledger._encode(signed)))
        expected = ledger._sha(ledger._encode([event, data]))
        self.assertEqual(ledger._verified_signature(row, ledger._encode(row)), expected)
        fresh = ledger.Ledger(self.path)
        self.assertFalse(fresh.add("prefix", event, data))
        self.assertEqual(fresh.inspect()[0], row)
        self.assertEqual(fresh._keys, {"prefix": expected})

    def test_noncanonical_or_damaged_event_headers_never_append(self):
        self.log.add("original", "study", {"observed": True})
        row = self.read()[0]
        expected = ledger._encode(row)
        bad = (
            expected.replace(b'"digest":', b'"digest": '),
            expected.replace(b'"observed":true', b'"observed":true,"observed":true'),
            expected.replace(b'"study"', b'"study-progress"'),
            ledger._encode({**row, "attempts": 99}),
            ledger._encode({k: v for k, v in row.items() if k != "event"}),
        )
        for payload in bad:
            old = ledger._PREFIX + payload + ledger._END
            self.path.write_bytes(old)
            with self.subTest(payload=payload), self.assertRaises(ValueError):
                ledger.Ledger(self.path).add("new", "study", {})
            self.assertEqual(self.path.read_bytes(), old)

    def test_recovery_finishes_each_partial_tail_once(self):
        self.log.add("old", "study", {"value": 5})
        for cut in (0, 1, 2, 3, 4, 19, -1, None):
            key = str(cut)
            old = self.path.read_bytes()

            def crash(f, offset, data, cut=cut):
                f.seek(offset)
                f.write(data[:cut])
                f.flush()
                raise OSError("interrupted")

            with (
                self.subTest(cut=cut),
                patch.object(self.log, "_write_tail", side_effect=crash),
                self.assertRaises(OSError),
            ):
                self.log.add(key, "check", {"n": 1})
            self.assertTrue(self.log.pending.exists())
            restored = ledger.Ledger(self.path)
            self.assertFalse(restored.add(key, "check", {"n": 1}))
            self.assertFalse(self.log.pending.exists())
            self.assertTrue(self.path.read_bytes().startswith(old.removesuffix(ledger._END)))
            self.assertEqual(self.read()[-1]["key"], key)
        self.assertEqual(len(self.read()), 9)

    def test_unknown_recovery_tail_and_damaged_pending_fail_closed(self):
        self.log.add("a", "study", {})
        with patch.object(self.log, "_write_tail", side_effect=OSError), self.assertRaises(OSError):
            self.log.add("b", "study", {})
        self.path.write_bytes(self.path.read_bytes() + b"extra")
        changed = self.path.read_bytes()
        with self.assertRaisesRegex(ValueError, "unknown benchmark tail"):
            self.log.check()
        self.assertEqual(self.path.read_bytes(), changed)
        self.log.pending.write_bytes(self.log.pending.read_bytes() + b"?")
        with self.assertRaisesRegex(ValueError, "recovery record"):
            self.log.check()
        self.assertEqual(self.path.read_bytes(), changed)

    def test_refuses_silent_rollback_deletion_and_corruption(self):
        self.log.add("a", "study", {"value": 5})
        first = self.path.read_bytes()
        self.log.add("b", "study", {"value": 7})
        full = self.path.read_bytes()
        for damaged in (
            first,
            full[:-1],
            b"{}",
            full.replace(b'"value":7', b'"value":8'),
            full.replace(b'"value":5', b'"value":5,"value":5'),
            full.replace(b"\n]}", b",\n\n]}"),
        ):
            self.path.write_bytes(damaged)
            with self.subTest(size=len(damaged)), self.assertRaises(ValueError):
                ledger.Ledger(self.path).add("c", "study", {})
            self.assertEqual(self.path.read_bytes(), damaged)
        self.path.unlink()
        with self.assertRaisesRegex(ValueError, "Missing prior"):
            ledger.Ledger(self.path).add("c", "study", {})
        self.assertFalse(self.path.exists())

    def test_concurrent_processes_and_threads_never_drop_results(self):
        def process(prefix):
            code = (
                "import sys;from pathlib import Path;from engine.ledger import Ledger;"
                "log=Ledger(Path(sys.argv[1]));"
                "[log.add(sys.argv[2]+str(n),'test',dict(x=n)) for n in range(6)]"
            )
            subprocess.run(
                [sys.executable, "-B", "-c", code, str(self.path), prefix],
                cwd=ROOT,
                check=True,
                capture_output=True,
                timeout=40,
            )

        def local(prefix):
            for i in range(6):
                self.log.add(prefix + str(i), "test", {"x": i})

        with ThreadPoolExecutor(max_workers=4) as pool:
            tasks = [
                pool.submit(fn, prefix)
                for fn, prefix in (
                    (process, "p"),
                    (process, "q"),
                    (local, "a"),
                    (local, "b"),
                )
            ]
            for task in tasks:
                task.result()
        self.assertEqual(self.log.check()["events"], 24)
        self.assertEqual(
            {row["key"] for row in self.read()}, {x + str(i) for x in "pqab" for i in range(6)}
        )

    def test_external_update_rejects_a_stale_position(self):
        self.log.add("start", "run", {"run": "A", "through": 0})
        cursor = self.log.cursor("A")
        ledger.Ledger(self.path).add("batch", "rounds", {"run": "A", "through": 1})
        with self.assertRaises(ledger.ConcurrentUpdate):
            self.log.add_many([("next", "rounds", {"run": "A", "through": 2})], expected=("A", cursor))
        self.assertEqual(self.log.cursor("A"), {"through": 1})

    def test_clone_establishes_its_tip_on_first_read_and_refuses_a_missing_release(self):
        self.log.add("one", "test", {})
        first = self.path.read_bytes()
        self.log.add("two", "test", {})
        clone = ledger.Ledger(self.root / "clone" / "benchmarks.json")
        clone.path.parent.mkdir()
        with patch.object(ledger, "_SHIPPED", clone.path), self.assertRaisesRegex(ValueError, "Missing"):
            clone.add("accidental-reset", "test", {})
        clone.path.write_bytes(self.path.read_bytes())
        clone.check()
        self.assertTrue(clone.tip.exists())
        clone.path.write_bytes(first)
        with self.assertRaisesRegex(ValueError, "shortened"):
            ledger.Ledger(clone.path).add("three", "test", {})
