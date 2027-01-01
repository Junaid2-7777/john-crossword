"""Offline transfer checks. All articles and reader inputs are synthetic."""

import json
import unittest
from copy import deepcopy
from unittest.mock import patch

from creator import policy
from engine import followup, formal, proof
from engine.edition import Edition
from news.acquire import canonical
from solver import referee
from tests.test_formal import _reseal
from tests.test_proof import _library
from tests.test_suite import _edition, _first_block

_IDS = ["audit-1", "audit-control-1", "audit-2", "audit-control-2"]


class FollowupTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.training_days = _first_block()
        cls.settings = {"seed": 77, "sample_size": 1, "isolated": False}
        cls.training = formal.train(cls.training_days, **cls.settings)
        # The first date offers a better choice after learning. The second has
        # one clue per word, forcing an identical decision and early stops.
        cls.days = [_edition(16, extra=True), _edition(18, direct=0, indirect=None)]
        cls.events = []
        cls.report = followup.run(cls.training, cls.days[::-1], on_event=cls.events.append)

    def test_all_seals_precede_attempts_and_completed_events_match(self):
        seals = [e for e in self.events if e["event"] == "sealed"]
        self.assertEqual(self.events[:4], seals)
        self.assertEqual([e["puzzle_id"] for e in seals], _IDS)
        done = [e for e in self.events if e["event"] == "completed"]
        self.assertEqual([e["puzzle_id"] for e in done], _IDS)
        self.assertEqual({e["event"] for e in self.events}, {"sealed", "attempt", "completed"})
        for seal, event in zip(seals, done, strict=True):
            row = self.report["rounds"][seal["round"] - 1]
            if seal["phase"] == "control":
                self.assertEqual(event["comparison"], row["comparison"])
                row = row["control"]
                state = policy.initial_state()
            else:
                self.assertEqual(seal["phase"], "audit")
                row = {k: v for k, v in row.items() if k not in ("control", "comparison")}
                state = self.training["frozen_state"]
            self.assertEqual(event["result"], row)
            self.assertEqual(seal["choice"], row["choice"])
            self.assertEqual(row["state_before"], state)
            self.assertEqual(row["state_after"], state)
            self.assertNotIn("update", row)
            attempts = [
                e for e in self.events if e["puzzle_id"] == seal["puzzle_id"] and e["event"] == "attempt"
            ]
            self.assertEqual(len(attempts), row["metrics"]["attempts"])

    def test_both_dates_count_even_when_one_choice_is_unchanged(self):
        report = json.loads(canonical(self.report))
        self.assertTrue(followup.verify(report))
        self.assertTrue(followup.verify(report, self.training))
        self.assertEqual(report["training_digest"], self.training["digest"])
        self.assertEqual(report["settings"], self.settings)
        self.assertEqual(report["initial_state"], self.training["frozen_state"])
        self.assertEqual(report["frozen_state"], report["initial_state"])
        summary = report["summary"]
        self.assertEqual(set(summary), set(self.training["summary"]))
        self.assertEqual((summary["actual_plays"], summary["reused_plays"]), (12, 0))
        matched = summary["matched"]
        self.assertEqual((matched["pairs"], matched["changed"], matched["tied"]), (2, 1, 1))
        self.assertEqual(matched["mean_distance_delta"], -0.5)
        for who in referee.PERSONAS:
            persona = summary["personas"][who]
            self.assertEqual(persona["matched"]["pairs"], 2)
            self.assertEqual(persona["matched"]["mean_distance_delta"], -0.5)
            self.assertEqual(persona["control"]["plays"], 2)
            self.assertEqual(persona["adaptive"]["plays"], 2)

    def test_a_worse_frozen_choice_remains_in_the_results(self):
        days = [_edition(16, direct=4), _edition(18, direct=4, extra=True)]
        summary = followup.run(self.training, days)["summary"]
        matched = summary["matched"]
        self.assertEqual((matched["improved"], matched["tied"], matched["regressed"]), (0, 1, 1))
        self.assertEqual(matched["mean_distance_delta"], 0.5)
        self.assertIn("fell behind on 1", summary["explanation"])

    def test_isolated_run_and_source_proof_include_all_four_boards(self):
        training = formal.train(self.training_days)
        library = _library(self.days)
        with (
            patch.object(policy, "update", side_effect=AssertionError("unexpected learning")),
            patch.object(referee, "play", wraps=referee.play) as play,
            patch.object(proof, "wire_check", wraps=proof.wire_check) as wire,
        ):
            report = followup.run(training, self.days)
            self.assertEqual((play.call_count, wire.call_count), (12, 4))
            result = proof.verify_sources(
                report, library, training=training, replay=True, recompile=True, check_wire=True
            )
            self.assertEqual((play.call_count, wire.call_count), (24, 8))
        library.verify_inputs.assert_called_once_with(report["days"], rebuild=True)
        self.assertEqual(result["report_digest"], report["digest"])
        self.assertEqual((result["wire_checks"], result["replayed_plays"]), (4, 12))
        self.assertEqual([item["puzzle_id"] for item in result["receipts"]], _IDS)
        self.assertTrue(all(item["wire"]["status"] == "PASS" for item in result["receipts"]))

    def test_event_edits_cannot_steer_decisions_or_update_training(self):
        original = canonical(self.training)

        def edit(event):
            for key in ("result", "choice", "state_before", "comparison", "attempt"):
                if key in event:
                    event[key].clear()

        self.assertEqual(followup.run(self.training, self.days, on_event=edit), self.report)
        self.assertEqual(canonical(self.training), original)

    def test_aborted_or_mismatched_fourth_seal_prevents_all_play(self):
        def abort(event):
            if event["puzzle_id"] == _IDS[-1]:
                raise OSError("journal failed")

        second = self.days[1]
        original = second.select

        def mismatch(state, **kwargs):
            choice = original(state, **kwargs)
            if state == policy.initial_state():
                choice["sample_digest"] = "0" * 64
            return choice

        with patch.object(Edition, "play") as play:
            with self.assertRaisesRegex(OSError, "journal"):
                followup.run(self.training, self.days, on_event=abort)
            with (
                patch.object(second, "select", side_effect=mismatch),
                self.assertRaisesRegex(ValueError, "control sample_digest"),
            ):
                followup.run(self.training, self.days)
            play.assert_not_called()

    def test_only_two_distinct_later_dates_under_the_original_search(self):
        first, second = self.days
        for group in (
            [first],
            [first, first],
            [first, second, _edition(19)],
            [self.training_days[-1], second],
            [_edition(10), first],
            [first.for_search(1), second],
        ):
            with self.subTest(days=[e.manifest["date"] for e in group]), self.assertRaises(ValueError):
                followup.run(self.training, group)

    def test_rehashed_forgery_of_scores_state_or_selections_fails(self):
        for path, value in (
            (("kind",), "training"),
            (("initial_state", "round"), 4),
            (("training_days", -1), self.report["days"][0]),
            (("rounds", 0, "update"), {}),
            (("rounds", 0, "state_after", "round"), 6),
            (("rounds", 0, "metrics", "attempts"), 0),
            (("rounds", 0, "comparison", "mean_distance_delta"), 0),
            (("rounds", 1, "control", "puzzle", "puzzle_id"), _IDS[1]),
            (("rounds", 1, "control", "state_before", "round"), 1),
            (("rounds", 1, "control", "choice", "sample_digest"), "0" * 64),
            (("rounds", 1, "control", "choice", "selection", "seed"), 42),
            (("rounds", 1, "control", "choice", "selection", "combination_count"), 0),
            (("summary", "matched", "pairs"), 1),
        ):
            report = deepcopy(self.report)
            node = report
            for part in path[:-1]:
                node = node[part]
            node[path[-1]] = value
            _reseal(report)
            with self.subTest(path=path), self.assertRaises(ValueError):
                followup.verify(report)

    def test_source_proof_checks_the_parent_before_loading_any_edition(self):
        library = _library(self.days)
        with self.assertRaisesRegex(ValueError, "training report"):
            proof.verify_sources(self.report, library)
        other = formal.train([*self.training_days[:4], _edition(15)], **self.settings)
        with self.assertRaisesRegex(ValueError, "training digest"):
            proof.verify_sources(self.report, library, training=other)
        report = {**self.report, "training_digest": other["digest"]}
        _reseal(report)
        with self.assertRaisesRegex(ValueError, "fifth update"):
            proof.verify_sources(report, library, training=other)
        report = deepcopy(self.report)
        report["settings"]["isolated"] = True
        _reseal(report)
        with self.assertRaisesRegex(ValueError, "training settings"):
            proof.verify_sources(report, library, training=self.training)
        library.edition.assert_not_called()

    def test_source_proof_rejects_a_replaced_control_article_or_altered_decision(self):
        for field, message in (("source", "article"), ("selection", "reconstructed choice")):
            report = deepcopy(self.report)
            control = report["rounds"][0]["control"]
            if field == "source":
                control["puzzle"]["words"][0]["source"]["url"] = "https://example.invalid/wrong"
            else:
                control["choice"]["selection"]["runner_up"]["loss"] = 3.0
            _reseal(report)
            self.assertTrue(followup.verify(report, self.training))
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, message):
                proof.verify_sources(report, _library(self.days), training=self.training)


if __name__ == "__main__":
    unittest.main()
