"""Synthetic controls for paired wording interventions. No news files are read."""

import unittest
from collections import Counter
from copy import deepcopy
from unittest.mock import patch

from tests.test_engine_edition import _fixture
from tools import variant_study as study


def _stories(*, gaps=0, leak=False):
    pack, clues = _fixture()
    for i, (article, item) in enumerate(zip(pack["articles"], clues["candidates"], strict=True)):
        clue = item["variants"][0]["clue"].replace("rescue", "market")
        article["title"] = f"{item['answer']} {clue} dispatch"
        article["body"] = article["title"] + "."
        gap = i <= gaps
        draft = {
            "clue": f"___ {clue} dispatch" if gap else f"Local report on {clue}",
            "rule": "headline_gap" if gap else "fact",
            "quality": 0.8,
            "evidence": article["title"],
        }
        if i == 0 and leak:
            draft["clue"] += " TIME"
        item["variants"] = [study.bank._variant(article, item, draft)]
        if i == 0:
            draft = {
                "clue": "Local sponsor of a coastal festival",
                "rule": "fact",
                "quality": 0.9,
                "evidence": "TEAM sponsored the coastal festival.",
            }
            article["body"] += " " + draft["evidence"]
            item["variants"].append(study.bank._variant(article, item, draft))
    return pack, clues


def _plan(pack, clues):
    with (
        patch.object(study.news, "load", return_value=pack),
        patch.object(study.bank, "load", return_value=clues),
    ):
        return study._plan(pack["date"])


class VariantStudyTests(unittest.TestCase):
    def test_pair_changes_one_clue_regardless_of_candidate_order(self):
        pack, clues = _stories()
        (pair,) = _plan(pack, clues).pairs
        self.assertEqual(pair.answer, "TEAM")
        self.assertEqual(pair.rules, {"direct": "headline_gap", "indirect": "fact"})
        self.assertTrue(pair.crossings)
        self.assertEqual(study._contrast(pair.puzzles, pair.slot), pair.crossings)
        clues["candidates"][0]["variants"].reverse()
        clues["candidates"].reverse()
        self.assertEqual(_plan(pack, clues).pairs, [pair])
        for field in ("clue", "answer", "topic", "source"):
            changed = deepcopy(pair.puzzles)
            other = next(w for w in changed["direct"]["words"] if w["id"] != pair.slot)
            other[field] = "tampered"
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, "exactly one"):
                study._contrast(changed, pair.slot)
        with self.assertRaisesRegex(ValueError, "exactly one"):
            study._contrast(dict.fromkeys(study.ARMS, pair.puzzles["direct"]), pair.slot)

    def test_partial_headline_hints_can_span_both_wordings(self):
        pack, clues = _stories()
        story = pack["articles"][0]
        item = clues["candidates"][0]
        item["variants"] = [
            study.bank._variant(
                story, item, {"clue": clue, "quality": 0.8, "rule": "fact", "evidence": story["body"]}
            )
            for clue in ("Cedar penalty signals local festival", "Local cedar festival sponsor")
        ]
        (pair,) = _plan(pack, clues).pairs
        self.assertEqual(pair.headline_cells, dict.fromkeys(study.ARMS, "headline_partial"))
        for puzzle in pair.puzzles.values():
            self.assertTrue(all("partial" not in word for word in puzzle["words"]))

    def test_both_variants_must_pass_the_whole_grid_policy(self):
        self.assertEqual(len(_plan(*_stories(gaps=1)).pairs), 1)
        self.assertFalse(_plan(*_stories(gaps=2)).pairs)
        self.assertFalse(_plan(*_stories(leak=True)).pairs)
        with patch.object(study, "MAX_PROBES", 0):
            bounded = _plan(*_stories())
        self.assertFalse(bounded.pairs)
        self.assertTrue(bounded.summary["limit_reached"])

    def test_changed_story_or_span_fails_before_a_reader_can_play(self):
        for change in ("date", "span"):
            pack, clues = _stories()
            if change == "date":
                pack["articles"][0]["published_date"] = "bad"
            else:
                clues["candidates"][0]["variants"][1]["evidence"]["start"] += 1
            with self.subTest(change=change), self.assertRaises(ValueError):
                _plan(pack, clues)
        with patch.object(study.news, "load") as load, self.assertRaisesRegex(ValueError, "Development"):
            study._plan("bad")
        load.assert_not_called()
        with self.assertRaisesRegex(ValueError, "Development"):
            study._inputs(["bad"])

    def test_non_hits_and_crossing_effects_are_separate(self):
        (pair,) = _plan(*_stories()).pairs
        crossing = next(iter(pair.crossings))
        other = next(w for w in pair.puzzles["direct"]["words"] if w["id"] == crossing)
        direct = [
            {"word": pair.slot, "guess": pair.answer},
            {"word": crossing, "guess": other["answer"]},
        ]
        for guess, status in (("", "blank"), ("WRNG", "wrong"), (None, "skipped")):
            indirect = [] if guess is None else [{"word": pair.slot, "guess": guess}]
            observations = {
                "indirect": {"attempts": indirect, "words_solved": 0, "gave_up": True},
                "direct": {"attempts": direct, "words_solved": 2, "gave_up": True},
            }
            m = study._observe(pair, observations)
            self.assertEqual(m[f"indirect_{status}"], 1)
            self.assertEqual(m["target_gains"], 1)
            self.assertEqual(m["other_gains"], 1)
            self.assertEqual(m["later_crossing_gains"], 1)
            self.assertEqual(m["direct_early_stops"], 1)
            moves = {"indirect": {}, "direct": {crossing: {**direct[1], "pattern": ".I.."}}}
            log = study._example(pair, "sports_fan", observations, moves)
            detail = log["changed_crossings"][crossing]
            self.assertEqual(detail["patterns"], {"direct": ".I..", "indirect": None})
            self.assertEqual(detail["source"], other["source"]["url"])
            reverse = study._observe(
                pair, dict(zip(study.ARMS, reversed(list(observations.values())), strict=True))
            )
            self.assertEqual(reverse["crossing_losses"], 1)
            self.assertEqual(reverse["target_losses"], 1)

    def test_all_plans_precede_reads_and_replay_is_independent_of_cached_indexes(self):
        plan = _plan(*_stories())
        events = []

        def prepare(day):
            events.append(day)
            return deepcopy(plan)

        real = study.referee.prepare

        def begin(articles, who):
            events.append(who)
            return real(articles, who)

        with (
            patch.object(study, "_inputs", return_value="frozen"),
            patch.object(study, "_plan", side_effect=prepare),
            patch.object(study.referee, "prepare", side_effect=begin),
            patch.object(study.policy, "update", side_effect=AssertionError),
        ):
            result = study.study()
        self.assertEqual(events[:3], list(study.PRACTICE))
        self.assertEqual(result["totals"]["full"]["pairs"], 3)
        self.assertEqual(result["totals"]["headline"]["pairs"], 6)
        for row in result["days"].values():
            self.assertEqual(row["outcomes"]["full"]["pairs"], 1)
            self.assertEqual(row["outcomes"]["headline"]["pairs"], 2)
        self.assertEqual(result["headline_anchors"]["indirect"]["0"]["trials"], 6)
        self.assertEqual(result["headline_anchors"]["direct"]["2+"]["trials"], 6)
        self.assertEqual(
            result["headline_rate_pairs"]["headline_indirect to headline_direct"]["pairs"], 6
        )
        (pair,) = plan.pairs
        independent = {}
        for arm in reversed(study.ARMS):
            independent[arm] = [
                study.referee.play(pair.puzzles[arm], plan.articles, who, isolated=False)[0]
                for who in study.referee.PERSONAS
            ]
        expected = study.news.digest([independent[k] for k in study.ARMS])
        self.assertTrue(all(row["trace_hash"] == expected for row in result["days"].values()))

    def test_drift_invalidates_measurement(self):
        plan = _plan(*_stories())
        with (
            patch.object(study, "_inputs", side_effect=["start", "changed"]),
            patch.object(study, "_plan", return_value=plan),
            patch.object(study.referee, "prepare") as player,
            self.assertRaisesRegex(RuntimeError, "changed during planning"),
        ):
            study.study()
        player.assert_not_called()
        plan.pairs[0].puzzles["direct"]["words"][0]["clue"] = "Changed"
        with self.assertRaisesRegex(ValueError, "Frozen plan"):
            study._run(plan, Counter(), {}, {}, {}, {})
