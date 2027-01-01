"""Bind historical ratings to their exact local passages and completed releases."""

import json
import unittest
from copy import deepcopy
from types import SimpleNamespace
from unittest.mock import Mock, patch

from engine import wording
from engine.library import DEVELOPMENT, Library
from news.edition import digest
from tests.test_final_review import _inputs
from tools import final_review, wording_review

PRACTICE = [{"kind": "suite", "id": "ref-practice-full-10000"}]
ALL = [*PRACTICE, {"kind": "finals", "id": "ref-finals", "receipt": {"wire_checks": 3}}]


class WordingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.library = Library(allowed_days=DEVELOPMENT)
        cls.saved = json.loads((wording_review.DOCS / "review_marks.json").read_bytes())

    def test_practice_recount_preserves_disagreement_and_changed_answers(self):
        store = Mock()
        with patch.object(wording.studies, "_read", return_value=self.saved) as read:
            view = wording.load(self.library, store, PRACTICE)
        read.assert_called_once_with(self.library, "review_marks.json")
        store.get.assert_not_called()
        self.assertEqual(set(view), {"original", "revision"})
        items = {}
        by_date = {}
        for label, count in (("original", 58), ("revision", 61)):
            rows = view[label]
            self.assertEqual(len(rows), 80)
            self.assertEqual(wording_review.clear(rows), count)
            self.assertEqual([r["date"] for r in rows], sorted(r["date"] for r in rows))
            by_date[label] = {(r["date"], r["answer"]): r["item"] for r in rows}
            for r in rows:
                article = self.library.day(r["date"]).articles[r["article"]]
                self.assertEqual((r["url"], r["topic"]), (article["url"], article["topic"]))
                self.assertIn(r["excerpt"], article["title"] + "\n" + article["body"])
                for person in ("A", "B"):
                    raw = self.saved["items"][r["item"] - 1][person]
                    self.assertEqual(r[person], {"flag": raw["flag"], "note": raw["reason"]})
                items[r["item"]] = r
        self.assertEqual(len(items), 138)
        self.assertEqual(sum(r["A"]["flag"] != r["B"]["flag"] for r in items.values()), 9)
        old, new = by_date.values()
        self.assertEqual(sum(old[key] != new[key] for key in old.keys() & new.keys()), 9)

    def test_overview_avoids_a_full_archive_read_and_ignores_missing_or_damaged_sheets(self):
        with (
            patch.object(self.library, "day") as day,
            patch.object(wording.studies, "_read", return_value=deepcopy(self.saved)) as read,
        ):
            self.assertFalse(wording.available(self.library, []))
            self.assertFalse(wording.available(SimpleNamespace(days=[]), PRACTICE))
            read.assert_not_called()
            self.assertTrue(wording.available(self.library, PRACTICE))
            read.return_value["items"][0]["clue"] += " changed"
            self.assertFalse(wording.available(self.library, PRACTICE))
            read.side_effect = FileNotFoundError
            self.assertFalse(wording.available(self.library, PRACTICE))
            day.assert_not_called()

    def test_modified_or_missing_sheets_and_unpublished_run(self):
        with patch.object(wording.studies, "_read", side_effect=FileNotFoundError) as read:
            self.assertIsNone(wording.load(self.library, None, []))
            read.assert_not_called()
            self.assertIsNone(wording.load(self.library, None, PRACTICE))
        for key in ("clue", "A", "revision"):
            changed = deepcopy(self.saved)
            row = next(r for r in changed["items"] if "revision" in r)
            if key == "clue":
                row[key] += " edit"
            elif key == "A":
                row[key]["reason"] = "Edited after play."
            else:
                row[key]["span"]["end"] -= 1
            with self.subTest(key=key), patch.object(wording.studies, "_read", return_value=changed):
                self.assertIsNone(wording.load(self.library, None, PRACTICE))

    def test_unverified_final_has_no_ratings(self):
        with (
            patch.object(wording, "_practice", return_value={}),
            patch.object(wording, "_finals") as get,
        ):
            for receipt in (None, {}):
                rows = [*PRACTICE, {**ALL[-1], "receipt": receipt}]
                self.assertNotIn("finals", wording.load(self.library, None, rows))
            get.assert_not_called()

    def test_final_joins_marks_by_mask_number_then_restores_board_order(self):
        raw, finals = _inputs()
        finals["digest"] = digest(finals)
        store = Mock()
        store.get.return_value = {"report": finals}

        def day(date):
            article = {"url": "https://example.org/story", "topic": "other", "published_date": date}
            return SimpleNamespace(
                articles={f"paper{i}": article for i in range(8)}, evidence=raw.day(date).evidence
            )

        books = SimpleNamespace(day=day)
        evidence = final_review.evidence(books, finals)
        reviews = {
            name: [{"item": i, "flag": "S", "note": f"{name}{i}"} for i in range(1, 25)]
            for name in ("A", "B")
        }
        sheet = final_review.compile_review(evidence, finals["digest"], reviews)
        with (
            patch.object(wording, "_practice", side_effect=lambda _: {"original": []}),
            patch.object(wording.studies, "_read", return_value=sheet),
        ):
            entries = wording.load(books, store, ALL)["finals"]
            store.get.assert_called_once_with("ref-finals", detail=True)
            self.assertEqual(len(entries), 24)
            self.assertEqual([e["id"] for e in entries], [f"{i}A" for i in range(1, 9)] * 3)
            for entry in entries:
                self.assertEqual(entry["A"]["note"], f"A{entry['item']}")
                self.assertEqual(entry["B"]["note"], f"B{entry['item']}")
                self.assertEqual(entry["excerpt"], "HIDDEN")
            sheet["reviews"]["A"][10]["note"] = "Changed"
            self.assertEqual(wording.load(books, store, ALL), {"original": []})


if __name__ == "__main__":
    unittest.main()
