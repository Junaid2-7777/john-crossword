"""A target is a score event on one whole play, including an early stop."""

from __future__ import annotations

import contextlib
import io
import json
import math
import tempfile
import unittest
from copy import deepcopy
from fractions import Fraction
from pathlib import Path
from unittest.mock import patch

from engine.target_forecast import _paths, evaluate
from tests.test_results import _fixtures
from tools import target_forecast as report
from tools.benchmark_study import _evidence


class PatternTests(unittest.TestCase):
    def test_unplayed_suffix_changes_neither_the_stop_nor_the_score(self):
        counts = [(3, 2)] * 8
        distribution, stop = _paths(counts, 1)
        p = Fraction(3, 5)
        self.assertEqual(distribution, [p**k * (1 - p) for k in range(8)] + [p**8])
        self.assertEqual(stop, 1 - p**8)

    def test_all_256_patterns_when_only_eight_misses_stop(self):
        distribution, stop = _paths([(1, 1)] * 8, 8)
        self.assertEqual(distribution, [Fraction(math.comb(8, k), 256) for k in range(9)])
        self.assertEqual(stop, Fraction(1, 256))

    def test_three_misses_on_the_last_clue_still_count_as_stopping(self):
        for length, expected in [(3, 1), (4, 0), (6, 0)]:
            distribution, stop = _paths([(1, 0)] * 5 + [(0, 1)] * 3, length)
            self.assertEqual(distribution[5], 1)
            self.assertEqual(stop, expected)

    def test_bad_input_length_or_limit(self):
        for n, limit in [(7, 3), (9, 3), (8, 0), (8, 9)]:
            with self.assertRaises(ValueError):
                _paths([(1, 2)] * n, limit)


class ForecastTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        packages, _, _, _ = _fixtures()
        cls.training, cls.audit, cls.finals = (item["report"] for item in packages[1:])

    def test_all_nine_forecasts_and_both_errors(self):
        info = evaluate(self.finals)
        self.assertEqual(info["plays"], 9)
        for field, prior in [("initial", "frozen_forecast"), ("updated", "forecast")]:
            errors = []
            for row, date in zip(self.finals["rounds"], info["dates"], strict=True):
                for play in row["puzzle"]["plays"]:
                    who = play["persona"]
                    chance = row["choice"][prior][who]["in_band_probability"]
                    self.assertAlmostEqual(date["readers"][who][field], chance)
                    errors.append((chance - (5 <= play["words_solved"] <= 6)) ** 2)
                self.assertAlmostEqual(date[field + "_error"], sum(errors[-3:]) / 3)
            self.assertAlmostEqual(info[field + "_error"], sum(errors) / 9)
        self.assertAlmostEqual(info["delta"], info["updated_error"] - info["initial_error"])

    def test_training_counts_only_later_puzzles_and_excludes_control(self):
        altered = deepcopy(self.training)
        for row in altered["rounds"]:
            del row["control"]
        del altered["rounds"][0]["puzzle"]
        self.assertEqual(evaluate(altered), evaluate(self.training))
        self.assertEqual(evaluate(altered)["plays"], 12)

    def test_stop_before_clue_eight_still_gets_one_vote(self):
        altered = deepcopy(self.audit)
        first = altered["rounds"][0]
        play = next(p for p in first["puzzle"]["plays"] if p["persona"] == "sports_fan")
        play.update(
            gave_up=True, words_solved=0, attempts=[{"word": f"{k}D", "guess": ""} for k in range(1, 4)]
        )
        first["metrics"]["solved"]["sports_fan"] = 0
        info = evaluate(altered)
        self.assertEqual(info["plays"], 6)
        row = info["dates"][0]["readers"]["sports_fan"]
        self.assertEqual(row["outcome"], 0)
        self.assertEqual(row["attempts"], 3)

    def test_reject_bad_order_probability_stop_and_duplicate_reader(self):
        for kind in ("order", "distribution", "stop", "persons", "rate", "prior", "schedule"):
            with self.subTest(kind=kind), self.assertRaises(ValueError):
                altered = deepcopy(self.finals)
                row = altered["rounds"][0]
                forecast = row["choice"]["forecast"]["sports_fan"]
                if kind == "order":
                    forecast["order"].reverse()
                if kind == "distribution":
                    forecast["distribution"][0] += 0.0001
                if kind == "stop":
                    forecast["stop_probability"] += 0.0001
                if kind == "persons":
                    plays = row["puzzle"]["plays"]
                    plays[-1] = plays[0]
                if kind == "rate":
                    forecast["word_probs"][forecast["order"][0]] = 0.0
                if kind == "prior":
                    altered["initial_state"]["round"] = 4
                if kind == "schedule":
                    altered["rounds"].pop()
                evaluate(altered)

    def test_study_log_and_article_include_all_results_without_guesses(self):
        output = report.build(self.training, self.audit, self.finals)
        self.assertEqual(_evidence("target_forecast", output)["result"], output)
        self.assertEqual(set(output["forecasts"]), {"training", "audit", "finals"})
        article = report.markdown(output)
        for date in self.finals["days"]:
            self.assertEqual(article.count("| " + date + " |"), 4)
        for key in ("clue", "answer", "guess"):
            self.assertNotIn(f'"{key}"', json.dumps(output))
        for value, word in [(-0.01, "lower"), (0.01, "higher"), (0, "unchanged")]:
            output["forecasts"]["finals"]["delta"] = value
            self.assertIn(f"**{word}**", report.markdown(output))

    def test_reprint_refuses_a_changed_report(self):
        data = report.build(self.training, self.audit, self.finals)
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        file = root / "study.json"
        with (
            patch.object(report, "Library"),
            patch.object(report, "REPORT", file),
            patch.object(report, "_published", return_value=data),
            contextlib.redirect_stdout(io.StringIO()),
        ):
            report.main(["--write"])
            report.main(["--check"])
            article = file.with_suffix(".md")
            original = article.read_bytes()
            article.write_bytes(original.replace(b"\n", b"\r\n"))
            report.main(["--check"])
            article.write_bytes(b"Changed article\n")
            with self.assertRaisesRegex(ValueError, "Saved target forecasts"):
                report.main(["--check"])
            with self.assertRaises(FileExistsError):
                report.main(["--write"])
            self.assertEqual(article.read_bytes(), b"Changed article\n")
            article.write_bytes(original)

            file.write_text("{}")
            with self.assertRaisesRegex(ValueError, "saved|Saved"):
                report.main(["--check"])
            with self.assertRaises((ValueError, FileExistsError)):
                report.main(["--write"])
            self.assertEqual(file.read_text(), "{}")
