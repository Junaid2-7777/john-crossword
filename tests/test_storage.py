"""Portable suite indexes, cache recovery and compatibility with old journals."""

import base64
import gzip
import sqlite3
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch

from engine import history, jobs, server
from news.acquire import canonical
from news.edition import digest
from tests.test_history import FixtureLibrary

_KEY = "ref-packed"


def _flip(raw, position):
    changed = bytearray(raw)
    changed[position] ^= 1
    return bytes(changed)


def _reseal(data):
    data["digest"] = digest({k: v for k, v in data.items() if k != "digest"})


class StorageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.library = FixtureLibrary()
        cls.source = history.History(":memory:")
        cls.addClassCleanup(cls.source.close)
        cfg = jobs.configure({"trials": 3, "sample_size": 1, "refresh": 1}, cls.library)
        cls.source.create("source", cfg, cls.library.fingerprint, jobs.count(cfg))
        result = jobs.Session(cls.library, cls.source, "source").execute()
        if result["status"] != "completed":
            raise RuntimeError(result["error"])
        cls.plain = jobs.bundle(cls.source, "source", _KEY)
        with patch.object(history, "PACK_AT", 1):
            cls.packed = jobs.bundle(cls.source, "source", _KEY)

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = self.library.data = Path(temp.name)
        self.path = self.home / "results" / f"{_KEY}.json.gz"
        self.store = history.History(self.home / "journal.sqlite")
        self.addCleanup(self.store.close)

    def publish(self, data):
        jobs.write_bundle(self.path, data)
        meta = data["meta"]
        ref = {
            "id": _KEY,
            "identity": meta["identity"],
            "days": meta["config"]["days"],
            "digest": data["digest"],
        }
        (self.path.parent / "index.json").write_bytes(canonical({"runs": [ref]}))

    def test_v1_and_v2_reproduce_every_header_and_exact_replay(self):
        for version, data in enumerate((self.plain, self.packed), 1):
            with self.subTest(version=version):
                self.assertEqual(data["format"], version)
                self.assertEqual(list(history.reference_headers(data)), self.plain["items"])
                self.publish(data)
                self.assertEqual(gzip.decompress(self.path.read_bytes()), canonical(data))
                self.assertEqual(jobs.read_bundle(self.library, _KEY), data)
                jobs.install_references(self.store, self.library)
                self.assertEqual(self.store.asset(_KEY), data["digest"])
                self.assertEqual(list(self.store.stream(_KEY, headers=True)), self.plain["items"])
                self.assertEqual(
                    b"".join(server._summary_csv(self.store, _KEY)),
                    b"".join(server._summary_csv(self.source, "source")),
                )
                for position in (1, 7, 15):
                    self.assertEqual(
                        jobs.resolve(self.library, self.store, _KEY, position),
                        jobs.resolve(self.library, self.source, "source", position),
                    )
                for filt in (
                    {"outcome": "target"},
                    {"outcome": "outside", "turn": 2},
                    {"outcome": "better"},
                    {"outcome": "worse"},
                    {"outcome": "same", "limit": 2, "offset": 1},
                    {"day": self.library.days[1]},
                ):
                    self.assertEqual(self.store.page(_KEY, **filt), self.source.page("source", **filt))
                self.assertEqual(jobs.bundle(self.store, _KEY, _KEY)["items"], self.plain["items"])

    def test_multiple_encoding_chunks_and_exact_terminal_position(self):
        # Reuse invented headers to test storage boundaries without playing thousands of games.
        data = deepcopy(self.packed)
        n = 1025
        data["items"] = []
        meta = data["meta"]
        meta.update(done=n, total=n, attempts=0, plays=0)
        meta["config"]["trials"] = n // 5
        for index in range(n):
            row = {**self.plain["items"][index % 5], "position": index + 1, "trial": index // 5 + 1}
            meta["attempts"] += row["attempts"]
            meta["plays"] += row["plays"]
            data["items"].append(history.pack_header(row))
        _reseal(data)
        self.assertEqual(history.reference_digest(data), data["digest"])
        self.publish(data)
        self.assertEqual(gzip.decompress(self.path.read_bytes()), canonical(data))
        self.store.install(data)
        self.assertEqual(self.store.one(_KEY, n), (row, None))
        self.assertEqual(self.store.page(_KEY, offset=n - 1)["items"], [row])

        last = {**row, "position": 500_000, "trial": 100_000, "selection_seed": 2**52 - 1}
        self.assertEqual(history._read_header(base64.b64decode(history.pack_header(last))), last)
        for bad in (
            {"trial": 1},
            {"position": 500_005},
            {"selection_seed": 2**52},
            {"digest": row["digest"] + "ff"},
            {"new_metric": 0},
            {"date": row["date"] + "x"},
            {"scores": dict.fromkeys(row["scores"], 9)},
        ):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                history.pack_header({**last, **bad})

    def test_corrupted_replacement_rolls_back_even_after_valid_earlier_rows(self):
        self.store.install(self.plain)
        original = self.store.page(_KEY)
        for mutation in ("checksum", "order", "length", "alphabet", "counters", "calendar"):
            data = deepcopy(self.packed)
            rows = data["items"]
            if mutation == "checksum":
                rows[-1] = base64.b64encode(_flip(base64.b64decode(rows[-1]), -8)).decode()
            elif mutation == "order":
                rows[-1], rows[-2] = rows[-2], rows[-1]
            elif mutation == "length":
                rows[-1] = rows[-1][:-1]
            elif mutation == "alphabet":
                rows[-1] = "?" * len(rows[-1])
            elif mutation == "counters":
                data["meta"]["attempts"] -= 1
            elif mutation == "calendar":
                data["meta"]["config"]["days"].reverse()
                data["meta"]["config"]["blocks"][0].reverse()
            _reseal(data)
            self.publish(data)
            with self.subTest(mutation=mutation):
                with self.assertRaises(ValueError):
                    jobs.read_bundle(self.library, _KEY)
                with self.assertRaises(ValueError):
                    jobs.install_references(self.store, self.library)
                self.assertEqual(self.store.asset(_KEY), self.plain["digest"])
                self.assertEqual(self.store.page(_KEY), original)

    def test_rejects_damaged_or_oversized_files_and_bad_metadata(self):
        self.publish(self.packed)
        raw = self.path.read_bytes()
        with patch.object(jobs, "_MAX_REFERENCE_BYTES", 100), self.assertRaises(ValueError):
            jobs.read_bundle(self.library, _KEY)
        for content in (raw[:-3], _flip(raw, -5), b"garbage", gzip.compress(b"[]")):
            self.path.write_bytes(content)
            with self.assertRaises(ValueError):
                jobs.read_bundle(self.library, _KEY)
        for field, value in (
            ("format", 3),
            ("format", True),
            ("items", "x"),
            ("report", {}),
            ("digest", "0" * 64),
        ):
            changed = {**self.packed, field: value}
            if field != "digest":
                _reseal(changed)
            with self.subTest(field=field), self.assertRaises(ValueError):
                self.store.install(changed)
        self.assertFalse(self.store.runs())

    def test_cache_damage_recovers_without_overwriting_local_history(self):
        self.publish(self.packed)
        self.store.create("local", self.plain["meta"]["config"], "test", 15)
        original = self.store.get("local")
        jobs.install_references(self.store, self.library)
        with patch.object(self.store, "install", side_effect=AssertionError("unnecessary reinstall")):
            jobs.install_references(self.store, self.library)
        old = self.store.one(_KEY, 4)
        db = self.store.db
        for pos in (0, 70, -1):
            with db:
                raw = db.execute(
                    "SELECT header FROM items WHERE run_id=? AND position=4", (_KEY,)
                ).fetchone()[0]
                db.execute(
                    "UPDATE items SET header=? WHERE run_id=? AND position=4", (_flip(raw, pos), _KEY)
                )
            with self.assertRaises(ValueError):
                self.store.one(_KEY, 4)
            jobs.install_references(self.store, self.library)
            self.assertEqual(self.store.one(_KEY, 4), old)
        with db:
            db.execute("DELETE FROM items WHERE run_id=? AND position=4", (_KEY,))
        jobs.install_references(self.store, self.library)
        self.assertEqual(self.store.one(_KEY, 4), old)
        self.assertEqual(self.store.get("local"), original)

    def test_old_page_size_and_local_records_survive_reopen(self):
        self.assertEqual(self.store.db.execute("PRAGMA page_size").fetchone()[0], 16384)
        old = self.home / "small.sqlite"
        db = sqlite3.connect(old)
        try:
            db.execute("PRAGMA page_size=4096")
            db.executescript(history.SCHEMA)
        finally:
            db.close()
        previous = history.History(old)
        previous.create("original", self.plain["meta"]["config"], "test", 15)
        previous.add("original", self.source.one("source", 1)[1], 0.1)
        previous.install(self.plain)
        previous.close()
        reopened = history.History(old)
        self.addCleanup(reopened.close)
        self.assertEqual(reopened.db.execute("PRAGMA page_size").fetchone()[0], 4096)
        self.assertEqual(reopened.get("original")["status"], "interrupted")
        reopened.install(self.packed)
        self.assertEqual(reopened.one("original", 1), self.source.one("source", 1))
        self.assertEqual(reopened.one(_KEY, 1)[0], self.plain["items"][0])


if __name__ == "__main__":
    unittest.main()
