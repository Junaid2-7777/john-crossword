"""The printed claims and the PDF's input marker use the same published reports."""

import unittest
from copy import deepcopy
from importlib.util import find_spec
from itertools import product
from unittest.mock import patch

from engine import brief
from news.edition import digest
from tests.test_results import _fixtures
from tools import one_page

PRINTER = all(find_spec(p) for p in ("reportlab", "pymupdf", "fontTools", "brotli"))


class OnePageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        packages, proofs, decision, _ = _fixtures()
        cls.training, cls.audit, cls.finals = [item["report"] for item in packages[1:]]
        cls.evidence = brief.source(digest("test"), digest(decision), proofs)

    def test_rate_table_excludes_priors_from_actual_observations(self):
        rows = one_page.learning(self.training)
        self.assertEqual(sum(r[1] for r in rows), self.training["summary"]["adaptive"]["attempts"])
        self.assertEqual(len(rows), 5)
        for _, hits, total, start, end in rows:
            self.assertAlmostEqual((start * 6 + hits) / (total + 6), end)
        damaged = deepcopy(self.training)
        damaged["frozen_state"]["counts"]["headline_direct"][1] += 1
        with self.assertRaises(ValueError):
            one_page.learning(damaged)

    def test_first_different_decision_even_if_it_failed(self):
        r, word, text = one_page.example(self.training)
        self.assertEqual(r["round"], 5)
        self.assertIsNone(word)
        self.assertIn("same puzzle", text)
        t = deepcopy(self.training)
        for row in t["rounds"][1:3]:
            row["comparison"].update(changed=True, answers_added=[row["puzzle"]["words"][0]["answer"]])
        t["rounds"][1]["comparison"]["mean_distance_delta"] = 1
        first, word, text = one_page.example(t)
        self.assertEqual(first["round"], 2)
        self.assertEqual(word, first["puzzle"]["words"][0])
        self.assertIn(word["answer"], text)

    def test_direction_uses_both_averages_including_ties_and_regressions(self):
        choices = {-1: "fell", 0: "held steady", 1: "rose"}
        for t, a in product(choices, repeat=2):
            with self.subTest(training=t, audit=a):
                train = deepcopy(self.training["summary"])
                train["matched"]["mean_distance_delta"] = t
                audit = {"summary": {"matched": {"mean_distance_delta": a}}}
                sentence, _ = one_page.assessment({"summary": train}, audit)
                if t == a == 0:
                    self.assertIn("tied", sentence)
                else:
                    self.assertIn(choices[t], sentence)
                    self.assertIn(choices[a], sentence)
                    self.assertLessEqual(sentence.index(choices[t]), sentence.index(choices[a]))

    @unittest.skipUnless(PRINTER, "Printing requires optional tools/report.txt")
    def test_real_pdf_one_page_with_bound_source_and_matching_bytes(self):
        inputs = (self.training, self.audit, self.finals, self.evidence)
        data = one_page.render(*inputs, scales={"example": {"pairs": 150000}})
        self.assertEqual(data, one_page.render(*inputs, scales={"example": {"pairs": 150000}}))
        entry = one_page.inspect(data, *inputs)
        self.assertEqual(entry, brief.receipt(data, self.evidence))
        with self.assertRaises(ValueError):
            brief.receipt(data, {**self.evidence, "digest": "0" * 64})
        with self.assertRaisesRegex(ValueError, "missing"):
            one_page.inspect(
                data,
                self.training,
                self.audit,
                {**self.finals, "summary": {"in_band": 99}},
                self.evidence,
            )

    @unittest.skipUnless(PRINTER, "Printing requires optional tools/report.txt")
    def test_longest_caption_and_the_earlier_send_disclosure_fit(self):
        note = (
            "The first different choice came in round 5. The creator changed the clue for "
            "WASHINGTON. Scores went from 2 / 3 / 5 with fixed rates to 4 / 5 / 6 with learning, "
            "in sports, entertainment and current affairs order."
        )
        with patch.object(one_page, "example", return_value=(self.training["rounds"][4], None, note)):
            inputs = (
                self.training,
                self.audit,
                {**self.finals, "send_date": "2027-01-02"},
                self.evidence,
            )
            raw = one_page.render(*inputs)
            one_page.inspect(raw, *inputs)
            import pymupdf

            with pymupdf.open(stream=raw, filetype="pdf") as doc:
                self.assertIn("1 Jan headlines", " ".join(doc[0].get_text().split()))
