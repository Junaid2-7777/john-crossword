"""Print synthetic rate interactions without opening a practice archive."""

import json
import re
import unittest
from copy import deepcopy

from creator.policy import CELLS
from solver.referee import PERSONAS
from tools import rate_report
from tools.rate_statistics import Totals


def _fixture(groups=None, outcomes=None):
    if groups is None:
        groups = [m % 4 for m in range(32)]
        outcomes = [[4, 7, 5, 24, 0, 0], [5, 5, 5, 24, 0, 0], [3, 3, 8, 22, 1, 1], [5, 6, 7, 24, 0, 0]]
    totals = Totals()
    for d in range(2, 6):
        totals.add(f"2000-01-{d:02d}", groups, outcomes)
    original = {groups[0], groups[-1]}
    replayed = 3 + 12 * len(original)
    attempts = 24 + 4 * sum(outcomes[i][3] for i in original)
    actual = 3 + 12 * len(outcomes)
    guessed = 24 + 4 * sum(row[3] for row in outcomes)
    return {
        **totals.summary(),
        "cells": list(CELLS),
        "reader_order": list(PERSONAS),
        "source": {"run": "synthetic-practice"},
        "trials": 1,
        "replayed_plays": replayed,
        "replayed_attempts": attempts,
        "added_plays": actual - replayed,
        "added_attempts": guessed - attempts,
        "actual_plays": actual,
        "actual_attempts": guessed,
        "table_digest": "a" * 64,
        "digest": "b" * 64,
    }


class RateReportTests(unittest.TestCase):
    def test_orders_and_removal_have_their_own_directions(self):
        report = _fixture()
        before = deepcopy(report)
        text = rate_report.markdown(report)
        self.assertEqual(report, before)
        self.assertEqual(rate_report.markdown(json.loads(json.dumps(report, sort_keys=True))), text)
        self.assertIn("The change was **-0.33333**", text)
        self.assertIn("| 1 · Full text, direct | -0.66667 | +1.66667 | -1.16667 |", text)
        self.assertIn("| 2 · Full text, indirect | +1.33333 | -0.33333 | +0.83333 |", text)
        self.assertIn("| 16 · Headline, partial | 0.00000 | 0.00000 | 0.00000 |", text)
        self.assertIn("| Current affairs | 4 | 0.00000 | 1.00000 | +1.00000 | 4 | 0 | 0 | 0 | 4 |", text)
        self.assertIn("| 2000-01-04 | 1 | 0.66667 | 0.33333 | -0.33333 | 0 | 0 | 1 | 0 | 0 |", text)
        self.assertIn("| 2000-01-05 | -1.16667 | +0.83333 | 0.00000 | 0.00000 | 0.00000 |", text)

    def test_every_mask_has_the_correct_binary_value_and_real_denominators(self):
        text = rate_report.markdown(_fixture())
        masks = re.findall(r"^\| (\d+) · `([01]{5})` \|", text, re.M)
        self.assertEqual(masks, [(str(i), f"{i:05b}") for i in range(32)])
        self.assertIn("| 0 · `00000` | 0.66667 | 0.00000 | 4 | 4 | 4 | 0 | 0 | 0 | 0 | 4 | 0 |", text)
        self.assertIn("| 1 · `00001` | 0.00000 | -0.66667 | 0 | 12 | 0 | 4 | 0 | 4 | 4 | 0 | 0 |", text)
        self.assertIn("| 2 · `00010` | 2.00000 | +1.33333 | 8 | 0 | 4 | 0 | 8 | 4 | 0 | 0 | 4 |", text)
        self.assertIn("| 31 · `11111` | 0.33333 | -0.33333 | 0 | 8 | 4 | 0 | 0 | 4 | 4 | 0 | 0 |", text)
        self.assertIn("**128 settings**", text)
        self.assertIn("| Original pairs, including round one | 27 | 216 |", text)
        self.assertIn("| Additional choices | 24 | 184 |", text)
        self.assertIn("| Total | 51 | 400 |", text)

    def test_regressions_and_ties_are_visible(self):
        good, bad = [5, 6, 5, 24, 0, 0], [7, 8, 4, 24, 0, 0]
        adverse = rate_report.markdown(_fixture([0, 1] * 16, [good, bad]))
        self.assertIn("The change was **+1.33333**", adverse)
        self.assertIn("rose on 4", adverse)
        self.assertIn("on 4 fixed boards and 0 learning boards", adverse)
        tied = rate_report.markdown(_fixture([0] * 32, [good]))
        self.assertIn("The change was **0.00000**", tied)
        self.assertIn("stayed the same on 4", tied)
        self.assertIn("| Additional choices | 0 | 0 |", tied)
        self.assertEqual(rate_report._signed(-1, 120 * 120_000), "-0.00000007")

    def test_inspection_paths_and_fingerprints_match_the_input(self):
        report = _fixture()
        text = rate_report.markdown(report)
        for item in (
            "(rate_plan.md)",
            "(rate_study.json)",
            "(rate_scores.jsonl.gz)",
            "(https://doi.org/10.1515/9781400881970-018)",
            "Learning → Try the rates",
            "`python -B -m tools.rate_study --check`",
            "`python -B -m tools.rate_study --check --replay`",
            report["source"]["run"],
            report["digest"],
            report["table_digest"],
        ):
            self.assertIn(item, text)

    def test_refuse_changed_order_missing_mask_or_inconsistent_contributions(self):
        for field in ("cells", "reader_order"):
            report = _fixture()
            report[field].reverse()
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, "order"):
                rate_report.markdown(report)
        report = _fixture()
        report["overall"]["masks"].pop()
        with self.assertRaisesRegex(ValueError, "complete"):
            rate_report.markdown(report)
        report = _fixture()
        report["readers"][PERSONAS[0]]["shares"][CELLS[2]] += 1
        with self.assertRaisesRegex(ValueError, "shares"):
            rate_report.markdown(report)
