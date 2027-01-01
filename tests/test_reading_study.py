"""Offline tests of the fixed-puzzle reading comparison on invented reports."""

import json
import unittest
from collections import Counter
from unittest.mock import patch

from tests.test_engine_edition import _fixture
from tools import reading_study as study


class ReadingStudyTests(unittest.TestCase):
    def test_rejects_non_development_and_duplicate_dates_before_loading(self):
        day = study.DAYS[0]
        with patch.object(study.news, "load") as load:
            for days in ([], [day, day], [day, "invalid"], [study.DAYS[-1], day]):
                with self.subTest(days=days), self.assertRaises(ValueError):
                    study.study(days)
            with self.assertRaises(ValueError):
                study._plan("invalid")
            load.assert_not_called()

    def test_all_choices_frozen_before_play_no_updates_and_repeatable(self):
        days = list(study.DAYS[-2:])
        events = []
        pack, bank = _fixture(12)

        def load(day):
            events.append(day)
            articles = [{**s, "published_date": day} for s in pack["articles"]]
            return {**pack, "date": day, "articles": articles}

        prepare = study.referee.prepare

        def start(articles, persona):
            events.append(persona)
            return prepare(articles, persona)

        with (
            patch.object(study.news, "load", side_effect=load),
            patch.object(study.bank, "load", return_value=bank),
            patch.object(study.referee, "prepare", side_effect=start),
            patch.object(study.referee, "_isolated", side_effect=AssertionError),
            patch.object(study.policy, "update", side_effect=AssertionError),
        ):
            result = study.study(days)
            self.assertEqual(events[:2], days)
            self.assertEqual(len(events), 2 + 2 * 3 * 3)
            self.assertEqual(result["days"][days[0]]["seeds"], [0])
            for day in days:
                row = result["days"][day]
                self.assertEqual(row["eligible_answer_sets"], 1)
                self.assertIsNone(row["fallback"])
                self.assertEqual(row["distance"], dict.fromkeys(study.BUDGETS, 6))
                self.assertEqual(row["in_band"], dict.fromkeys(study.BUDGETS, 0))
            pack["articles"].reverse()
            bank["candidates"].reverse()
            self.assertEqual(json.loads(json.dumps(result)), study.study(days))
        for budget in study.BUDGETS:
            self.assertEqual(result["totals"][budget]["boards"]["count"], 2)
            cells = result["totals"][budget]["cells"]
            self.assertEqual(set(cells), set(study.policy.CELLS))
            self.assertEqual(sum(sum(counts.values()) for counts in cells.values()), 48)
            for who in study.referee.PERSONAS:
                row = result["totals"][budget][who]
                self.assertEqual(row["scores_0_to_8"], [0] * 8 + [2])
                self.assertEqual(row["attempts"] + row["skipped"], 16)

    def test_partial_is_counted_for_non_specialists_and_not_shown_to_readers(self):
        pack, bank = _fixture()
        bank["candidates"][0]["variants"][0]["partial"] = True
        with (
            patch.object(study.news, "load", return_value=pack),
            patch.object(study.bank, "load", return_value=bank),
        ):
            plan = study._plan(pack["date"])
            result = study.study([pack["date"]])
        self.assertNotIn("partial", json.dumps(plan.boards[0].puzzle))
        for budget in study.BUDGETS:
            cells = result["totals"][budget]["cells"]
            self.assertEqual(cells["headline_partial"]["hit"], 2)
            self.assertEqual(cells["full_direct"]["hit"], 6)

    def test_only_new_headlines_can_change_the_initial_leader(self):
        pack, bank = _fixture(12)
        day = pack["date"]
        pack["articles"] = pack["articles"][:8] + [
            s for s in pack["articles"][8:] if s["topic"] == "other"
        ]
        with (
            patch.object(study.news, "load", return_value=pack),
            patch.object(study.bank, "load", return_value=bank),
        ):
            plan = study._plan(day)
            selected = {s["id"] for s in plan.articles["10"]}
            extra = next(s for s in pack["articles"] if s["id"] not in selected)
            extra["title"] = "FARM cedar penalty"
            result = study.study([day])
        self.assertEqual(result["examples"]["displaced"]["answer"], "TEAM")
        self.assertEqual(result["examples"]["displaced"]["rival"], "FARM")
        self.assertEqual(result["examples"]["displaced"]["rival_source"], extra["url"])
        for who in study.referee.PERSONAS:
            row = result["pairs"]["10-full"][who]
            self.assertEqual(row["headline_only_pairs"], 1)
            self.assertGreaterEqual(row["answer_displaced"], 1)
            self.assertEqual(result["pairs"]["100-full"][who]["headline_only_pairs"], 0)

    def test_stops_on_last_slot_remain_distinct_from_stops_with_skips(self):
        counts = Counter()
        for solved in (4, 5):
            record = {
                "words_solved": solved,
                "gave_up": True,
                "attempts": [{"guess": "HIT"}] * solved + [{"guess": ""}] * 3,
            }
            study._tally(counts, record, {})
        self.assertEqual(counts["early_stops"], 1)
        self.assertEqual(counts["last_stops"], 1)
        self.assertEqual(counts["skipped"], 1)
        self.assertEqual(counts["blanks"], 6)
        self.assertEqual(counts["in_band"], 1)

    def test_headline_only_example_names_the_two_budgets_actually_compared(self):
        word = {"id": "1A", "answer": "TEAM", "source": {"url": "test"}, "clue": "Local club"}
        board = study._Board(4, {"news_date": "example", "words": [word]}, {}, "", {})
        attempt = {
            "hit": True,
            "guess": "TEAM",
            "pattern": "....",
            "score": 1,
            "margin": 1,
            "reason": "",
        }
        record = {"words_solved": 0, "persona": "sports_fan", "attempts": []}
        old = (record, "", {"1A": {"rivals": set(), "leader": "", "attempt": None}})
        new = (
            {**record, "words_solved": 1, "attempts": [attempt]},
            "",
            {"1A": {"headlines": {}, "leader": "TEAM", "attempt": attempt}},
        )
        examples = {}
        study._compare(
            Counter(), old, new, board, examples, {}, headlines_only=True, budgets=("100", "full")
        )
        self.assertEqual(set(examples), {"headline_only_score"})
        trials = examples["headline_only_score"]["attempts"]
        self.assertIsNone(trials["100"])
        self.assertEqual(trials["full"]["guess"], "TEAM")

    def test_rejects_changed_board_or_reading_projection(self):
        pack, bank = _fixture()
        with (
            patch.object(study.news, "load", return_value=pack),
            patch.object(study.bank, "load", return_value=bank),
        ):
            plan = study._plan(pack["date"])
            who = study.referee.PERSONAS[0]
            articles = plan.articles["10"]
            player = study.referee.prepare(articles, who)
            plan.boards[0].board_hash = "tampered"
            with self.assertRaisesRegex(ValueError, "Board"):
                study._measure(articles, who, player, plan.boards[0])
            with patch.object(study.referee, "prepare") as prepare:
                prepare.return_value._texts = (("a headline", "unexpected text"),)
                with self.assertRaisesRegex(ValueError, "projection"):
                    study.study([pack["date"]])
                prepare.return_value.play.assert_not_called()

    def test_same_pattern_rival_loss_requires_an_attempt_and_an_added_contender(self):
        word = {"id": "1A", "answer": "TEAM"}
        board = study._Board(0, {"words": [word]}, {}, "", {})
        hit = {"hit": True, "pattern": "....", "guess": "TEAM"}
        miss = {"hit": False, "pattern": "....", "guess": "FARM", "reason": "Two clue terms match."}
        tie = {
            **miss,
            "guess": "",
            "reason": "The two strongest candidates are too close to call.",
            "alternatives": [{"word": "TEAM"}, {"word": "FARM"}],
        }
        for attempt, previous, expected in (
            (miss, set(), 1),
            (tie, set(), 1),
            (miss, {"FARM"}, 0),
            ({**miss, "pattern": "F..."}, set(), 0),
            (None, set(), 0),
        ):
            first = {"rivals": previous, "leader": "TEAM", "attempt": hit}
            last = {"headlines": {"FARM": "new title"}, "leader": "FARM", "attempt": attempt}
            old = ({"words_solved": 1, "attempts": [hit]}, "", {"1A": first})
            new = ({"words_solved": 0, "attempts": [attempt]}, "", {"1A": last})
            counts = Counter()
            study._compare(counts, old, new, board, None, {}, headlines_only=True)
            self.assertEqual(counts["same_pattern_new_rival_losses"], expected)
            self.assertEqual(counts["hits_lost"], 1)
            self.assertEqual(counts["farther"], 1)
