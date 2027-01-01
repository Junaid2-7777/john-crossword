"""The fast dashboard index checks every byte and never grants access on its own."""

import gzip
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from creator import bank
from engine.library import DATA, Library
from news import edition

DAY = "2026-12-20"


class CatalogueTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.data = Path(tmp.name)
        for folder in ("news", "banks"):
            (self.data / folder).mkdir()
            (self.data / folder / f"{DAY}.json.gz").write_bytes(
                (DATA / folder / f"{DAY}.json.gz").read_bytes()
            )

    def change(self, folder, change, *, seal=True):
        path = self.data / folder / f"{DAY}.json.gz"
        item = json.loads(gzip.decompress(path.read_bytes()))
        change(item)
        if seal:
            item.pop("digest")
            item["digest"] = edition.digest(item)
        path.write_bytes(gzip.compress(json.dumps(item).encode()))

    def test_list_and_identity_defer_deep_checks_until_day_access(self):
        lib = Library(self.data)
        with (
            patch.object(edition, "verify", wraps=edition.verify) as reads,
            patch.object(bank, "verify", wraps=bank.verify) as clues,
        ):
            info = lib.list()
            fingerprint = lib.identity(lib.days)
            self.assertEqual(len(info["editions"]), 1)
            self.assertFalse(reads.called)
            self.assertFalse(clues.called)
            record = lib.day(DAY)
            self.assertEqual(record.summary, info["editions"][0])
            self.assertEqual(lib.identity([DAY]), fingerprint)
            self.assertIs(lib.day(DAY), record)
            reads.assert_called_once()
            clues.assert_called_once()

    def test_corrupt_summaries_and_cross_date_swaps_fail_early(self):
        self.change("banks", lambda item: item["stats"].update(answers=5000), seal=False)
        with self.assertRaises(ValueError):
            Library(self.data).list()
        self.change("banks", lambda item: item.update(date="2026-12-19"))
        with self.assertRaises(ValueError):
            Library(self.data).list()
        self.change("banks", lambda item: item.update(date=DAY, edition_digest="changed"))
        with self.assertRaises(ValueError):
            Library(self.data).identity([DAY])

    def test_article_digest_and_attribution_checked_before_boot(self):
        self.change("news", lambda item: item.update(index_count=0), seal=False)
        with self.assertRaises(ValueError):
            Library(self.data).list()
        self.change("news", lambda item: item.update(credit={}))
        with self.assertRaises(ValueError):
            Library(self.data).list()

    def test_resealed_invalid_clue_never_reaches_search_or_evidence(self):
        def change(item):
            first = item["candidates"][0]
            first["variants"][0]["evidence"]["end"] = 1

        self.change("banks", change)
        lib = Library(self.data)
        lib.list()
        with self.assertRaises(ValueError):
            lib.day(DAY)
        with self.assertRaises(ValueError):
            lib.edition(DAY)

    def test_no_invisible_day_becomes_visible_via_identity(self):
        lib = Library(self.data, allowed_days=())
        self.assertEqual(lib.list()["editions"], [])
        with self.assertRaises(LookupError):
            lib.identity([DAY])

    def test_one_snapshot_pins_both_inputs_between_listing_and_play(self):
        lib = Library(self.data)
        first = lib.list()
        self.change("news", lambda item: item.update(index_count=0), seal=False)
        self.assertEqual(lib.day(DAY).summary, first["editions"][0])
        with self.assertRaises(ValueError):
            Library(self.data).list()
