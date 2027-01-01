"""Repeat misses on synthetic archived editions. No network or persistent cache."""

import copy
import datetime as dt
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from news import acquire, edition
from tests.test_snapshot import DAY, INDEXED, FakeSite, reseal

LATER = "2027-01-06T10:00:00+05:30"
FIRST = "/news/timely/index.md"
SECOND = "/news/revision/index.md"
LAST = "/news/late/index.md"


class Archive(FakeSite):
    def __init__(self, responses):
        super().__init__()
        self.responses = responses

    def get(self, path):
        if not self.responses.get(path):
            return super().get(path)
        self.calls.append(path)
        response = self.responses[path].pop(0)
        if isinstance(response, int):
            raise ValueError(f"HTTP {response}")
        if isinstance(response, str):
            return response
        raise response


class UnavailableTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.index = self.root / DAY / "index.json"
        self.receipt = self.root / DAY / "acquisition.json"

    def collect(self, responses, archived=True, when=LATER, **kwargs):
        site = Archive(responses)
        with patch.object(acquire, "dt", wraps=dt) as clock, patch("builtins.print"):
            clock.datetime.now.return_value = dt.datetime.fromisoformat(when)
            clock.datetime.fromisoformat.side_effect = dt.datetime.fromisoformat
            acquire.acquire(site, DAY, cache=self.root, archived=archived, **kwargs)
        return site.calls

    def build(self):
        return edition.build(DAY, self.root, archived=True)

    def test_second_pass_only_after_final_page_and_only_on_request(self):
        responses = {FIRST: [404, 410], SECOND: [410, 404]}
        self.assertEqual(
            self.collect(copy.deepcopy(responses), archived=False)[1:], [FIRST, SECOND, LAST]
        )
        with self.assertRaisesRegex(ValueError, "missing"):
            self.build()
        # Cached pages stay intact during a resumed full sweep.
        self.assertEqual(self.collect(responses), [FIRST, SECOND, FIRST, SECOND])
        pack = self.build()
        self.assertEqual(pack["index_count"], 3)
        self.assertEqual(len(pack["articles"]), 1)
        self.assertEqual(pack["excluded"], {"unavailable": 2, "duplicate_event": 0})
        self.assertEqual(
            pack["unavailable"],
            [
                {"url": acquire.BASE + FIRST, "position": 1, "statuses": [404, 410]},
                {"url": acquire.BASE + SECOND, "position": 2, "statuses": [410, 404]},
            ],
        )
        edition.store(pack, self.root)
        self.assertEqual(edition.load(DAY, self.root), pack)
        with self.assertRaisesRegex(ValueError, "missing"):
            edition.build(DAY, self.root)
        self.assertEqual(edition.build(DAY, self.root, allow_partial=True)["excluded"]["missing"], 2)

    def test_successful_retry_is_identical_to_normal_cached_edition(self):
        calls = self.collect({FIRST: [404]})
        self.assertEqual(calls[1:], [FIRST, SECOND, LAST, FIRST])
        pack = self.build()
        self.assertNotIn("unavailable", pack)
        self.assertNotIn("unavailable", pack["excluded"])
        report = self.receipt.read_bytes()
        self.collect({}, archived=False)
        self.assertEqual(self.receipt.read_bytes(), report)
        self.assertEqual(edition.build(DAY, self.root), pack)

    def test_no_credit_for_an_interrupted_sweep_or_mixed_failure(self):
        self.collect({FIRST: [404, 404]})
        for interruption in (PermissionError(), TimeoutError(), RuntimeError(), KeyboardInterrupt()):
            with self.subTest(interruption=interruption):
                with self.assertRaises(type(interruption)):
                    self.collect({FIRST: [404, interruption]})
                with self.assertRaisesRegex(ValueError, "missing"):
                    self.build()
        for failures in (
            [410, 429],
            [404, 500],
            [410, "<html>"],
            [ValueError("Unexpected publisher path")],
        ):
            with self.subTest(failures=failures):
                self.collect({FIRST: failures})
                with self.assertRaisesRegex(ValueError, "missing"):
                    self.build()

    def test_unrelated_absent_cache_file_and_index_drift_block_the_build(self):
        self.collect({FIRST: [404, 404]})
        raw = self.index.read_bytes()
        index = json.loads(raw)
        index["rows"].reverse()
        self.index.write_bytes(acquire.canonical(index))
        with self.assertRaisesRegex(ValueError, "Archive evidence"):
            self.build()
        self.index.write_bytes(raw)
        acquire.story_path(self.index.parent, "/news/late/").unlink()
        with self.assertRaisesRegex(ValueError, "Archive evidence"):
            self.build()

    def test_archived_option_cannot_loosen_live_or_partial_checks(self):
        for kwargs in ({"cap": 1}, {"core": True}, {"when": INDEXED}):
            with self.subTest(kwargs=kwargs), self.assertRaisesRegex(ValueError, "Archive checks"):
                self.collect({}, **kwargs)
        self.collect({FIRST: [404]}, archived=False, when=INDEXED)
        live = edition.build(DAY, self.root, allow_partial=True, as_indexed=True)
        self.assertEqual(live["excluded"]["missing"], 1)
        with self.assertRaisesRegex(ValueError, "later index date"):
            self.collect({FIRST: [404, 404]})
        with self.assertRaisesRegex(ValueError, "later index date"):
            self.build()
        for kwargs in ({"allow_partial": True}, {"as_indexed": True}):
            with self.subTest(kwargs=kwargs), self.assertRaisesRegex(ValueError, "Archive checks"):
                edition.build(DAY, self.root, archived=True, **kwargs)

    def test_invalid_cached_paths_cannot_produce_an_exclusion(self):
        self.collect({FIRST: [404]}, archived=False)
        index = json.loads(self.index.read_bytes())
        index["rows"][0]["link"] = "/news/2027/nested/"
        self.index.write_bytes(acquire.canonical(index))
        with self.assertRaisesRegex(ValueError, "Invalid archive index"):
            self.collect({})

    def test_invalid_or_incomplete_receipt_cannot_produce_an_exclusion(self):
        self.collect({FIRST: [410, 410]})
        receipt = json.loads(self.receipt.read_bytes())
        for change in (
            {"finished": None},
            {"requested": 1},
            {"errors": []},
            {"errors": [["/news/timely/", "HTTP 403"]]},
            {"unavailable": {"/news/timely/": [500, 410]}},
        ):
            with self.subTest(change=change):
                self.receipt.write_bytes(acquire.canonical({**receipt, **change}))
                with self.assertRaises(ValueError):
                    self.build()

    def test_rehashing_does_not_hide_invalid_exclusions(self):
        self.collect({FIRST: [410, 410]})
        pack = self.build()
        for change in (
            {"position": 0},
            {"position": 4},
            {"url": "https://example.org/gone/index.md"},
            {"url": pack["articles"][0]["url"] + "index.md"},
            {"statuses": [404]},
            {"statuses": [404, 403]},
        ):
            forged = copy.deepcopy(pack)
            forged["unavailable"][0].update(change)
            reseal(forged)
            with self.subTest(change=change), self.assertRaisesRegex(ValueError, "archive exclusion"):
                edition.verify(forged)
        for change in ({"coverage_through": LATER, "retrieved_at": LATER}, {"unavailable": []}):
            forged = {**pack, **change}
            reseal(forged)
            with self.subTest(change=change), self.assertRaises(ValueError):
                edition.verify(forged)
