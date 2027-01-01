"""Verify optional index-time editions using a synthetic publisher and isolated archives."""

import copy
import datetime as dt
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from news import acquire, edition

DAY = "2027-01-05"
INDEXED = f"{DAY}T09:45:30+05:30"
TITLE = "City library opens a new reading room"


class FakeSite:
    license = "fixture"

    def __init__(self):
        self.calls = []
        self.pages = {}
        rows = []
        for slug, published, updated in (
            ("timely", INDEXED, INDEXED),
            ("revision", f"{DAY}T04:15:00+00:00", f"{DAY}T04:15:30.000001+00:00"),
            ("late", f"{DAY}T09:45:31+05:30", f"{DAY}T09:45:31+05:30"),
        ):
            path = f"/news/{slug}/"
            url = acquire.BASE + path
            rows.append(f"- [{TITLE}]({url}index.md): News. (India, 05 January 2027, 09:45 IST)")
            # The late revision would normally win deduplication on corroboration.
            extra = "2. [City](https://example.org/city)" if slug == "revision" else ""
            self.pages[path + "index.md"] = f"""---
canonical: "{url}"
url: "{url}index.md"
site: "AllIndia.news"
language: "en-IN"
published: "{published}"
updated: "{updated}"
---
# {TITLE}
_Readers visited the room._

Published 05 January 2027, 09:45 IST by AllIndia.news.

## Regular mode
{"Residents brought books for the new library shelves. " * 9}

## Sources
1. [Library](https://example.org/library)
{extra}
"""
        self.pages["/news/2027/01/05/index.md"] = "\n".join(rows)

    def get(self, path):
        self.calls.append(path)
        return self.pages[path]


def collect(site, **kwargs):
    with patch.object(acquire, "dt", wraps=dt) as clock, patch("builtins.print"):
        clock.datetime.now.return_value = dt.datetime.fromisoformat(INDEXED)
        acquire.acquire(site, DAY, **kwargs)


def reseal(pack):
    pack["digest"] = edition.digest({k: v for k, v in pack.items() if k != "digest"})


class SnapshotTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.cache = self.root / "first"
        self.site = FakeSite()
        collect(self.site, cache=self.cache)

    def test_each_attempt_has_its_own_cache_and_default_is_dynamic(self):
        self.assertEqual(len(self.site.calls), 4)
        collect(self.site, cache=self.cache)
        self.assertEqual(len(self.site.calls), 4)
        second = self.root / "second"
        default = self.root / "default"
        with patch.object(acquire, "CACHE", default):
            collect(self.site, cache=second)
            self.assertFalse(default.exists())
            collect(self.site)
        self.assertEqual(self.site.calls, self.site.calls[:4] * 3)
        for cache in (second, default):
            self.assertTrue((cache / DAY / "index.json").is_file())

    def test_exact_boundary_kept_and_later_changes_removed_before_deduplication(self):
        pack = edition.build(DAY, self.cache, as_indexed=True)
        edition.verify(pack)
        self.assertEqual(pack["coverage_through"], INDEXED)
        self.assertEqual(pack["retrieved_at"], INDEXED)
        self.assertEqual(pack["index_count"], 3)
        self.assertEqual(pack["excluded"], {"after_index": 2, "duplicate_event": 0})
        self.assertEqual(sum(pack["counts"].values()), 1)
        self.assertEqual([a["url"] for a in pack["articles"]], [acquire.BASE + "/news/timely/"])
        self.assertEqual(pack["articles"][0]["published_at"], INDEXED)
        self.assertEqual(pack["articles"][0]["updated_at"], INDEXED)

    def test_ordinary_build_has_no_snapshot_fields_or_restrictions(self):
        plain = edition.build(DAY, self.cache)
        self.assertEqual(plain, edition.build(DAY, self.cache, as_indexed=False))
        edition.verify(plain)
        self.assertNotIn("coverage_through", plain)
        self.assertEqual(plain["excluded"], {"duplicate_event": 2})
        self.assertEqual(plain["articles"][0]["url"], acquire.BASE + "/news/revision/")

    def test_cutoff_requires_a_local_timestamp_on_the_edition_day(self):
        path = self.cache / DAY / "index.json"
        index = json.loads(path.read_bytes())
        snapshot = edition.build(DAY, self.cache, as_indexed=True)
        for bad in (
            None,
            f"{DAY}T09:45:30",
            f"{DAY}T04:15:30Z",
            f"{DAY}T04:15:30+00:00",
            f"{DAY}T09:45:30+05:00",
            "2027-01-06T09:45:30+05:30",
        ):
            with self.subTest(retrieved=bad):
                path.write_bytes(acquire.canonical({**index, "retrieved": bad}))
                with self.assertRaises(ValueError):
                    edition.build(DAY, self.cache, as_indexed=True)
                forged = {**snapshot, "coverage_through": bad, "retrieved_at": bad}
                reseal(forged)
                with self.assertRaises(ValueError):
                    edition.verify(forged)

    def test_rehashing_cannot_hide_a_different_cutoff_or_late_timestamp(self):
        snapshot = edition.build(DAY, self.cache, as_indexed=True)
        for key in ("coverage_through", "retrieved_at"):
            forged = {**snapshot, key: f"{DAY}T09:45:31+05:30"}
            reseal(forged)
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, "cutoff"):
                edition.verify(forged)
        for key in ("published_at", "updated_at"):
            forged = copy.deepcopy(snapshot)
            forged["articles"][0][key] = f"{DAY}T04:15:30.000001+00:00"
            reseal(forged)
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, "after index"):
                edition.verify(forged)
