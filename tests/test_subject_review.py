"""Small synthetic checks for the practice subject review. No article packs are opened."""

import unittest

from tools import subject_review as review


class SubjectReviewTest(unittest.TestCase):
    def test_balanced_order_independent_sample_and_common_id_changes(self):
        new = {("d", str(i)): {"topic": "sports"} for i in range(55)}
        new["d", "extra"] = {"topic": "other"}
        old = new.copy()
        old["d", "0"] = {"topic": "other"}
        del old["d", "extra"]
        chosen, changes = review.samples(old, new)
        self.assertEqual(len(chosen), 51)
        self.assertIn(("d", "extra"), chosen)
        self.assertEqual(changes, {("d", "0")})
        reverse = dict(reversed(new.items()))
        self.assertEqual((chosen, changes), review.samples(old, reverse))

    def test_changes_and_representatives_are_distinct(self):
        url = "https://example.org/old/"
        previous = {"date": "d", "id": review.digest(url)[:16], "url": url, "topic": "sports"}
        replacement = {"date": "d", "id": "new", "topic": "other", "url": "new", "text_hash": "test"}
        new = {("d", "new"): replacement, ("d", "shared"): {"topic": "other"}}
        marks = {
            "items": [{"date": "d", "id": "shared", "old": "entertainment"}],
            "original_only": [previous],
            "revised_only": [replacement],
        }
        old = review.restore(new, marks)
        self.assertEqual(set(old), {("d", "shared"), ("d", previous["id"])})
        self.assertEqual(old["d", "shared"]["topic"], "entertainment")
        self.assertEqual(new["d", "shared"]["topic"], "other")

    def test_alternate_may_match_without_primary_agreement(self):
        rows = [
            {
                "item": 1,
                "old": "sports",
                "new": "other",
                "A": {"primary": "S", "alternate": "O"},
                "B": {"primary": "O", "alternate": "-"},
            }
        ]
        self.assertEqual(review.matches(rows, "old", alternates=False), [1, 0, 0])
        self.assertEqual(review.matches(rows, "new", alternates=False), [0, 1, 0])
        self.assertEqual(review.matches(rows, "new", alternates=True), [1, 1, 1])
