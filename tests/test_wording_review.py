"""Exercise the archived editorial checks without opening an article edition."""

import unittest
from unittest.mock import patch

from tools import wording_review as review


def marked(a, b):
    return {"A": {"flag": a}, "B": {"flag": b}}


class WordingReviewTest(unittest.TestCase):
    def test_overlap_and_agreement(self):
        rows = [marked("-", "-"), marked("RS", "R"), marked("-", "S"), marked("S", "S")]
        ratings, agreement = review.counts(rows)
        self.assertEqual(ratings, ["1/1", "2/2", "1/0", "2/3", "2/1"])
        self.assertEqual(agreement, [1, 1, 2, 4, 2, 2])

    def test_shared_item_moved_slot_and_change_to_the_same_answer(self):
        slot = {"answer": "ROME", "article_id": "city"}

        def item(n, day, flag, **keys):
            return {"date": day, "item": n, **marked(flag, flag), **keys}

        same = item(1, "11", "-", original={**slot, "id": "1A"}, revision={**slot, "id": "3D"})
        old = item(2, "12", "S", original=slot)
        new = item(3, "12", "-", revision=slot)
        output = review.tables([same, old, new])[-1]
        self.assertIn("| Same wording | 1 | 1 | 1 |", output)
        self.assertIn("| New wording | 1 | 0 | 1 |", output)
        new["revision"] = {**slot, "article_id": "another"}
        with self.assertRaisesRegex(ValueError, "different article"):
            review.tables([same, old, new])

    def test_changed_packet_or_rating_stops_before_source_lookup(self):
        import json

        data = json.loads((review.DOCS / "review_marks.json").read_text(encoding="utf-8"))
        review.verify_packet(data["items"])
        with patch.object(review, "load") as load:
            data["items"][0]["B"]["reason"] += " extra"
            with self.assertRaisesRegex(ValueError, "reader B"):
                review.verify_sheets(data)
            data["items"][0]["date"] = "different"
            with self.assertRaisesRegex(ValueError, "packet"):
                review.verify_sheets(data)
            load.assert_not_called()
