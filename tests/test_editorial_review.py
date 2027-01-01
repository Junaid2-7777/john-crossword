"""Synthetic fixtures for the practice review sheets. No news is loaded."""

import unittest
from types import SimpleNamespace
from unittest.mock import patch

from tools import editorial_review as review


def _rows(start):
    for day in range(start, start + 5):
        for slot in range(1, 9):
            yield {
                "date": f"2026-12-{day}",
                "id": f"{slot}A",
                "letters": 4,
                "clue": "Host of the summer fair",
                "answer": "ROME",
                "excerpt": "Rome hosted the summer fair.",
                "private": "extra metadata",
            }


def _fixture():
    day = "2026-12-11"
    slot = {"id": "1A", "variant_index": 1, "answer": "ROME", "clue": "Host of the summer fair"}
    choice = {"words": [slot], "id": "chosen"}
    rounds = [{"date": day, "choice": choice, "control": {"choice": None}}] * 5
    book = SimpleNamespace(pack={}, manifest={"bank_digest": "sealed"})
    draft = {"rule": "fixture", "evidence": {}, "excerpt": "Rome hosted the summer fair."}
    entry = {"variants": [None, draft], "article_id": "sample"}
    article = {"url": "example", "id": "sample", "published_date": day}
    source = SimpleNamespace(
        bank={"digest": "sealed"},
        articles={"sample": article},
        evidence=lambda _: {"1A": entry},
    )
    return book, rounds, source, draft


class EditorialSheetTest(unittest.TestCase):
    def test_mask_is_an_allowlist_and_keeps_slot_order(self):
        with patch.object(review, "_block", side_effect=_rows):
            masked = review.sheet()
            full = review.sheet(reveal=True)
        self.assertEqual(len(masked), 80)
        for clue, original in zip(masked, full, strict=True):
            self.assertEqual(clue, {k: original[k] for k in ("date", "id", "letters", "clue")})

    def test_reject_duplicates_and_other_dates(self):
        with (
            patch.object(review, "_block", side_effect=lambda _: _rows(11)),
            self.assertRaises(ValueError),
        ):
            review.sheet()
        with patch.object(review, "load") as load, self.assertRaises(ValueError):
            list(review._block(12))
        load.assert_not_called()

    def test_full_search_and_exact_chosen_variant(self):
        book, rounds, source, draft = _fixture()
        with (
            patch.object(review, "load", return_value=book) as load,
            patch.object(review.formal, "train", return_value={"rounds": rounds}) as train,
            patch.object(review.bank, "load"),
            patch.object(review, "Day", return_value=source),
        ):
            rows = list(review._block(11))
            self.assertEqual(
                [c.args[0] for c in load.call_args_list], [f"2026-12-{i}" for i in range(11, 16)]
            )
            self.assertTrue(
                all(c.kwargs == {"budget": "full", "layout_seed": 0} for c in load.call_args_list)
            )
            train.assert_called_once_with([book] * 5, seed=0, sample_size=None, isolated=False)
            self.assertEqual(rows[0]["excerpt"], draft["excerpt"])
            draft["excerpt"] = "The location was Jerome."
            with self.assertRaisesRegex(ValueError, "Answer or date"):
                list(review._block(11))
            source.bank["digest"] = "different"
            with self.assertRaisesRegex(ValueError, "Changed bank"):
                list(review._block(11))
