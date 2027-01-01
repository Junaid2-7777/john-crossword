"""The retrospective reconstructs only the evidence retained before each IST cutoff."""

from __future__ import annotations

import json
import unittest
from copy import deepcopy
from unittest.mock import patch

from creator import bank, syntax, validation
from engine.edition import Edition
from news import edition
from tests.test_sparse import _example
from tools import prefix_study as study

DAY = "2026-12-18"


def _row(i, published, updated):
    return {
        "id": i,
        "url": f"https://example.invalid/practice/{i}",
        "published_date": DAY,
        "published_at": DAY + "T" + published,
        "updated_at": DAY + "T" + updated,
        "title": f"Blossoms in the valley {i}",
        "body": "Blossoms appeared in bloom.",
        "topic": "other",
    }


class PrefixTests(unittest.TestCase):
    def test_published_report_covers_every_cutoff_and_only_practice_dates(self):
        report = json.loads(study.REPORT.read_bytes())
        self.assertEqual(report["settings"], study.SETTINGS)
        self.assertEqual(tuple(d["date"] for d in report["days"]), study.DAYS)
        self.assertEqual(report["totals"], study.summarize(report["days"]))
        for day in report["days"]:
            previous = -1
            for case in day["cases"]:
                self.assertGreater(case["articles"], previous)
                previous = case["articles"]
                self.assertEqual(sum(case["article_topics"].values()), case["articles"])
                self.assertEqual(sum(case["answer_topics"].values()), case["answers"])
                if case["status"] == "no_grid":
                    self.assertEqual((case["grids"], case["combinations"]), (0, 0))
                    continue
                self.assertTrue(0 < case["grids"] <= case["combinations"])
                self.assertGreaterEqual(case["gap_cap"], case["gaps_forced_by_events"])
                self.assertLessEqual(case["nodes"], study.SETTINGS["max_nodes"])

    def test_guard_precedes_input_access(self):
        self.assertEqual(study.DAYS, tuple(f"2026-12-{i}" for i in range(11, 21)))
        with patch.object(edition, "load") as opened:
            for invalid in ("", "2026-12-10", "2026-12-11T00:00", "../12", None):
                with self.subTest(day=invalid), self.assertRaises(ValueError):
                    study.measure_day(invalid)
        opened.assert_not_called()

    def test_revision_must_be_chronological_aware_and_same_day_in_ist(self):
        for pub, upd in (
            ("03:10+05:30", "03:09+05:30"),
            ("03:10", "03:10+05:30"),
            ("03:10+05:30", "23:59Z"),
        ):
            with self.subTest(published=pub, updated=upd), self.assertRaises(ValueError):
                study._available_at(_row(1, pub, upd), DAY)

    def test_exclusive_cutoff_and_no_lookahead_or_reader(self):
        rows = [
            _row(1, "03:59:59+05:30", "04:45:00+05:30"),
            _row(2, "01:00:00+02:00", "01:00:00+02:00"),
            _row(3, "03:00:00+05:30", "03:59:59+05:30"),
            _row(4, "02:00:00+05:30", "07:00:00+05:30"),
        ]
        pack = {"date": DAY, "digest": "test", "articles": rows}
        analysis = {"format": 1, "parser": syntax.PARSER, "date": DAY, "digest": "test", "syntax": {}}
        before = deepcopy((pack, analysis))
        with (
            patch.object(edition, "load", return_value=pack),
            patch.object(syntax, "load", return_value=analysis),
            patch.object(bank, "compile_bank", wraps=bank.compile_bank) as compiler,
            patch.object(bank, "load", side_effect=AssertionError("Full-day bank accessed")),
            patch.object(Edition, "select", side_effect=AssertionError("Choice attempted")),
            patch.object(Edition, "play", side_effect=AssertionError("Play attempted")),
        ):
            day = study.measure_day(DAY)
        self.assertEqual((pack, analysis), before)
        cases = day["cases"]
        self.assertEqual([c["articles"] for c in cases], [1, 2, 3])
        self.assertEqual(cases[0]["before_ist"], ["04:00", "04:30"])
        self.assertEqual(cases[1]["before_ist"], ["04:45"])
        self.assertEqual([c["article_topics"]["other"] for c in cases], [1, 2, 3])
        self.assertEqual(compiler.call_count, 3)
        self.assertEqual(
            [[r["id"] for r in call.args[0]["articles"]] for call in compiler.call_args_list],
            [[3], [2, 3], [1, 2, 3]],
        )
        totals = study.summarize([day])
        self.assertTrue(all(total["no_grid"] == 1 for total in totals.values()))
        cases[1]["before_ist"].append("04:45")
        with self.assertRaisesRegex(ValueError, "duplicated"):
            study.summarize([day])

    def test_subsetting_syntax_keeps_only_available_core_articles(self):
        article = _row(1, "02:00+05:30", "03:00+05:30")
        article["topic"] = "sports"
        later = {**article, "id": 2}
        data = {
            "format": 1,
            "parser": syntax.PARSER,
            "date": DAY,
            "syntax": {1: {"title": [], "body": []}, 2: {}},
        }
        with patch.object(bank, "compile_bank", wraps=bank.compile_bank) as compiler:
            sub, _ = study._project({"date": DAY, "articles": [article, later]}, data, [article])
        self.assertEqual(set(compiler.call_args.args[1]["syntax"]), {1})
        self.assertEqual(compiler.call_args.args[1]["edition_digest"], sub["digest"])
        self.assertEqual(set(data["syntax"]), {1, 2})

    def test_exact_gap_requirements_and_topic_relaxations(self):
        with (
            patch.object(Edition, "select", side_effect=AssertionError("Choice attempted")),
            patch.object(Edition, "play", side_effect=AssertionError("Play attempted")),
        ):
            clean = study._measure(*_example(validation.CORE_TOPICS))
            relaxed = study._measure(*_example(gaps=5, details=2))
            one_topic = study._measure(*_example(("sports",)))
        self.assertEqual((clean["status"], clean["gap_cap"]), ("clean", 2))
        self.assertEqual((relaxed["status"], relaxed["core_topics_on_grid"]), ("relaxed", 2))
        self.assertEqual(relaxed["gaps_forced_by_events"], 5)
        self.assertEqual(relaxed["gap_cap"], 5)
        self.assertEqual(relaxed["nonheadline_gaps_required"], 2)
        self.assertEqual(one_topic["reason"], "too_few_topics")

    def test_eight_answers_can_still_be_too_few_events(self):
        pack, clues = _example()
        clues["candidates"][0]["event_id"] = clues["candidates"][1]["event_id"]
        row = study._measure(pack, clues)
        self.assertEqual((row["answers"], row["events"], row["grids"]), (8, 7, 0))
        self.assertIsNone(row["gaps_forced_by_events"])
        self.assertEqual(row["event_topics"], row["answer_topics"])
        self.assertEqual(row["reason"], "too_few_events")
        clues["edition_digest"] = "unrelated"
        with self.assertRaisesRegex(ValueError, "different edition"):
            study._measure(pack, clues)


if __name__ == "__main__":
    unittest.main()
