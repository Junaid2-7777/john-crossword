"""Resume invented archive sweeps using only a temporary cache and scripted responses."""

import gzip
import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from datetime import date, datetime
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, call, patch

from news import acquire, edition
from tests.fixtures.news import ARTICLE, DAY, LABEL, ROW, TITLE, URL
from tools import prepare, protocol

INDEX = LABEL.format(url=URL, title=TITLE)
GAP = "/news/invented-absent-page/"
SECOND = LABEL.format(url=acquire.BASE + GAP, title="Another invented event")
REGISTRATION = {"registered_at_ist": "2027-01-01T10:30:00+05:30"}


class ArchiveTests(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.home = root / "archive" / DAY
        self.receipt = self.home / "acquisition.json"
        self.index = self.home / "index.json"
        self.checkpoint = self.home / "closed.json"
        self.page = acquire.story_path(self.home, ROW["link"])
        self.site = SimpleNamespace(license="fixture", get=Mock())

        class Clock(datetime):
            @classmethod
            def now(cls, tz=None):
                return cls(2027, 1, 1, 11, tzinfo=acquire.IST).astimezone(tz)

        self.enterContext(redirect_stdout(io.StringIO()))
        self.enterContext(patch.object(acquire, "dt", SimpleNamespace(datetime=Clock, date=date)))
        self.enterContext(patch.object(acquire, "CACHE", self.home.parent))
        self.enterContext(patch.object(edition, "PACKS", root / "sealed"))
        self.enterContext(patch.object(protocol, "_now", return_value=Clock.now(acquire.IST)))
        self.publisher = self.enterContext(patch.object(prepare, "_site", return_value=self.site))
        self.assemble = self.enterContext(patch.object(prepare, "_assemble", return_value="ready"))

    def prepare(self):
        prepare._prepare_day(DAY, REGISTRATION)

    def test_parse_interruption_preserves_completed_sweep_including_confirmed_absence(self):
        self.site.get.side_effect = [
            INDEX + "\n" + SECOND,
            ARTICLE,
            ValueError("HTTP 404"),
            ValueError("HTTP 410"),
        ]
        self.assemble.side_effect = [KeyboardInterrupt, "ready"]
        with self.assertRaises(KeyboardInterrupt):
            self.prepare()
        before = self.receipt.read_bytes()
        self.publisher.side_effect = AssertionError("requested an already completed sweep")
        self.prepare()
        pack = self.assemble.call_args.args[0]
        edition.verify(pack)
        self.assertEqual(self.assemble.call_args_list, [call(pack), call(pack)])
        self.assertEqual(pack["unavailable"][0]["statuses"], [404, 410])
        self.assertEqual(self.receipt.read_bytes(), before)
        self.assertEqual(protocol._read_record(self.checkpoint)["edition"], pack["digest"])

    def test_interrupted_initial_crawl_reuses_index_and_requests_only_the_missing_page(self):
        self.site.get.side_effect = [INDEX + "\n" + SECOND, ARTICLE, KeyboardInterrupt]
        with self.assertRaises(KeyboardInterrupt):
            self.prepare()
        self.assertFalse(self.receipt.exists())
        before = self.index.read_bytes()
        self.site.get.reset_mock()
        self.site.get.side_effect = [ValueError("HTTP 410"), ValueError("HTTP 410")]
        self.prepare()
        self.assertEqual(self.site.get.call_args_list, [call(GAP + "index.md")] * 2)
        self.assertEqual(before, self.index.read_bytes())
        self.assemble.assert_called_once()

    def test_interrupted_recheck_keeps_unresolved_errors_out_of_the_edition(self):
        self.site.get.side_effect = [INDEX, "invalid format", KeyboardInterrupt, ARTICLE]
        with self.assertRaisesRegex(ValueError, "Unresolved archive pages"):
            self.prepare()
        self.assertFalse(self.checkpoint.exists())
        with self.assertRaises(KeyboardInterrupt):
            self.prepare()
        self.assertEqual(set(json.loads(self.receipt.read_bytes())), {"date", "started"})
        self.assemble.assert_not_called()
        self.prepare()
        self.assertEqual(self.site.get.call_args_list[1:], [call(ROW["link"] + "index.md")] * 3)
        pack = self.assemble.call_args.args[0]
        edition.verify(pack)
        self.assertNotIn("unavailable", pack)

    def test_changed_content_and_lost_evidence_cannot_trigger_a_fresh_crawl(self):
        self.site.get.side_effect = [INDEX, ARTICLE]
        self.prepare()
        self.publisher.side_effect = AssertionError("new sweep")
        original_page = self.page.read_bytes()
        self.page.write_bytes(gzip.compress(ARTICLE.replace("players", "winners").encode()))
        with self.assertRaises(FileExistsError):
            self.prepare()
        self.page.unlink()
        with self.assertRaisesRegex(ValueError, "saved pages"):
            self.prepare()
        self.page.write_bytes(original_page)
        original_receipt = self.receipt.read_bytes()
        self.receipt.unlink()
        with self.assertRaisesRegex(ValueError, "lost its completed sweep"):
            self.prepare()
        self.receipt.write_bytes(original_receipt)
        self.index.unlink()
        with self.assertRaisesRegex(ValueError, "lost its original index"):
            self.prepare()
        self.assemble.assert_called_once()

    def test_mismatched_sweep_evidence_is_fatal_even_before_the_first_build(self):
        self.site.get.side_effect = [
            INDEX + "\n" + SECOND,
            ARTICLE,
            ValueError("HTTP 404"),
            ValueError("HTTP 410"),
        ]
        acquire.acquire(self.site, DAY, archived=True)
        self.publisher.side_effect = AssertionError("new sweep")
        receipt = json.loads(self.receipt.read_bytes())
        for change in (
            {"finished": "2027-01-01T10:59:59+05:30"},
            {"finished": "2027-01-01T11:00:01+05:30"},
            {"requested": 1},
            {"date": "2026-12-19"},
            {"errors": []},
            {"index_digest": "0" * 64},
            {"unavailable": {GAP: [503, 410]}},
        ):
            self.receipt.write_bytes(acquire.canonical({**receipt, **change}))
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.prepare()
        self.assemble.assert_not_called()
        self.assertFalse(self.checkpoint.exists())
