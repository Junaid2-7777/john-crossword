"""Synthetic, offline checks of the formal lifecycle and its emitted records."""

import json
import re
import unittest
from copy import deepcopy
from unittest.mock import patch

from creator import policy
from engine import formal
from engine.edition import Edition
from init.check_puzzle import check
from news.acquire import canonical
from news.edition import digest
from solver import referee
from tests.test_suite import _edition, _first_block

_SEND = "2026-12-21"


def _held_out():
    return [_edition(day, extra=True) for day in (16, 18, 20)]


def _reseal(report):
    report["digest"] = digest({k: v for k, v in report.items() if k != "digest"})


class FormalTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.training_days = _first_block()
        cls.final_days = _held_out()
        cls.training_events, cls.final_events = [], []
        cls.settings = {"seed": 77, "sample_size": 1, "isolated": False}
        cls.training = formal.train(
            cls.training_days, **cls.settings, on_event=cls.training_events.append
        )
        cls.final = formal.finals(
            cls.training,
            cls.final_days,
            send_date=_SEND,
            isolated=False,
            on_event=cls.final_events.append,
        )

    def test_five_updates_only_from_adaptive_plays_then_fifteen_independent_controls(self):
        report = self.training
        self.assertEqual(report["format"], 1)
        self.assertEqual(report["kind"], "training")
        self.assertEqual(report["days"], [f"2026-12-{i}" for i in range(11, 16)])
        self.assertEqual(report["settings"], self.settings)
        self.assertEqual(
            report["manifests"], {e.manifest["date"]: e.manifest for e in self.training_days}
        )
        state = policy.initial_state()
        self.assertEqual(report["initial_state"], state)
        for i, row in enumerate(report["rounds"], 1):
            control = row["control"]
            self.assertEqual(row["round"], i)
            self.assertEqual(row["date"], report["days"][i - 1])
            self.assertEqual(row["state_before"], state)
            self.assertEqual(row["puzzle"]["puzzle_id"], f"round-{i}")
            self.assertEqual(control["puzzle"]["puzzle_id"], f"control-{i}")
            self.assertEqual(check(row["puzzle"]), [])
            self.assertEqual(check(control["puzzle"]), [])
            state, update = policy.update(state, row["choice"], row["puzzle"]["plays"])
            self.assertEqual(row["state_after"], state)
            self.assertEqual(row["update"], update)
            self.assertEqual(control["state_before"], policy.initial_state())
            self.assertEqual(control["state_after"], policy.initial_state())
            self.assertNotIn("update", control)
            for key in ("sample_digest", "pool_digest", "manifest_digest"):
                self.assertEqual(row["choice"][key], control["choice"][key])
            for choice in (row["choice"], control["choice"]):
                self.assertEqual(choice["selection"]["sample_size"], 1)
                self.assertEqual(choice["selection"]["seed"], 77)
            self.assertEqual(
                row["comparison"],
                policy.compare(
                    row["choice"], row["puzzle"]["plays"], control["choice"], control["puzzle"]["plays"]
                ),
            )
        self.assertEqual(state, report["frozen_state"])
        self.assertEqual(state["round"], 5)
        first = report["rounds"][0]
        self.assertEqual(first["choice"], first["control"]["choice"])
        self.assertEqual(first["audits"], first["control"]["audits"])
        self.assertIsNot(first["audits"], first["control"]["audits"])

    def _check_event_stream(self, events, result, phase):
        number, day, puzzle_id = result["round"], result["date"], result["puzzle"]["puzzle_id"]
        for event in events:
            self.assertEqual(
                (event["phase"], event["round"], event["date"], event["puzzle_id"]),
                (phase, number, day, puzzle_id),
            )
        self.assertEqual(events[0]["event"], "sealed")
        self.assertEqual(events[0]["choice"], result["choice"])
        self.assertEqual(events[0]["state_before"], result["state_before"])
        self.assertEqual(events[0]["manifest_digest"], result["choice"]["manifest_digest"])
        self.assertEqual(events[-1]["event"], "completed")
        self.assertEqual(
            events[-1]["result"], {k: v for k, v in result.items() if k not in ("comparison", "control")}
        )
        expected = [(who, a) for who in referee.PERSONAS for a in result["audits"][who]["attempts"]]
        self.assertEqual([(e["persona"], e["attempt"]) for e in events[1:-1]], expected)
        self.assertTrue(all(e["event"] == "attempt" for e in events[1:-1]))

    def test_event_order_and_freeze_boundary(self):
        events = self.training_events
        checkpoints = [
            (event["phase"], event["round"], event["event"])
            for event in events
            if event["event"] != "attempt"
        ]

        def phase_events(phase):
            return [(phase, i, name) for i in range(1, 6) for name in ("sealed", "completed")]

        self.assertEqual(
            checkpoints, phase_events("training") + [("training", 5, "frozen")] + phase_events("control")
        )
        frozen = next(e for e in events if e["event"] == "frozen")
        self.assertEqual(frozen["frozen_state"], self.training["frozen_state"])
        for row in self.training["rounds"]:
            for phase, result in (("training", row), ("control", row["control"])):
                stream = [
                    e
                    for e in events
                    if e["phase"] == phase and e["round"] == row["round"] and e["event"] != "frozen"
                ]
                self._check_event_stream(stream, result, phase)
                if phase == "control":
                    self.assertEqual(stream[-1]["comparison"], row["comparison"])

    def test_callback_returns_and_edits_cannot_steer_decisions(self):
        def scribble(event):
            if "result" in event:
                event["result"]["state_after"]["counts"].clear()
            if "frozen_state" in event:
                event["frozen_state"]["counts"].clear()
            if "choice" in event:
                event["choice"]["words"].clear()
            if "attempt" in event:
                event["attempt"]["guess"] = "INVALID"
            return {"stop": True}

        with (
            patch.object(policy, "update", wraps=policy.update) as update,
            patch.object(policy, "compare", wraps=policy.compare) as compare,
        ):
            report = formal.train(self.training_days[::-1], **self.settings, on_event=scribble)
        self.assertEqual((update.call_count, compare.call_count), (5, 5))
        self.assertEqual(report, self.training)
        scores = formal.finals(
            report, self.final_days[::-1], send_date=_SEND, isolated=False, on_event=scribble
        )
        self.assertEqual(scores, self.final)

    def test_abort_before_attempt_and_before_control_selection(self):
        def stop(event):
            if event["event"] == "sealed":
                raise OSError("journal failed")

        with patch.object(Edition, "play") as play, self.assertRaisesRegex(OSError, "journal"):
            formal.train(self.training_days, on_event=stop)
        play.assert_not_called()

        def stop_at_freeze(event):
            if event["event"] == "frozen":
                raise TimeoutError

        # The first day has two selection calls, its seal and the reader's input check.
        first = self.training_days[0]
        with (
            patch.object(first, "select", wraps=first.select) as select,
            self.assertRaises(TimeoutError),
        ):
            formal.train(self.training_days, isolated=False, on_event=stop_at_freeze)
        self.assertEqual(select.call_count, 2)

    def test_invalid_audit_cannot_trigger_an_update_or_publish_a_completed_round(self):
        first = self.training_days[0]
        play = first.play
        events = []

        def corrupt(*args, **kwargs):
            result = play(*args, **kwargs)
            result["audits"]["sports_fan"]["board_hash"] = "changed"
            return result

        with (
            patch.object(first, "play", side_effect=corrupt),
            patch.object(policy, "update") as update,
            self.assertRaisesRegex(ValueError, "masked board"),
        ):
            formal.train(self.training_days, isolated=False, on_event=events.append)
        update.assert_not_called()
        self.assertEqual({e["event"] for e in events}, {"sealed", "attempt"})

    def test_matched_results_exclude_round_one_and_use_attempt_weighting(self):
        summary = self.training["summary"]
        self.assertEqual(
            (summary["pairs"], summary["actual_plays"], summary["reused_plays"]), (5, 30, 0)
        )
        self.assertEqual(summary["adaptive"]["plays"], 15)
        self.assertEqual(summary["control"]["plays"], 15)
        self.assertEqual(summary["adaptive"]["skipped"], 14)
        self.assertEqual(summary["adaptive"]["attempts"], 106)
        primary = summary["matched"]
        self.assertEqual(primary["pairs"], 4)
        self.assertEqual((primary["improved"], primary["tied"], primary["regressed"]), (1, 2, 1))
        self.assertEqual(primary["mean_distance_delta"], 0)
        self.assertEqual(primary["adaptive"]["mean_distance"], 2.25)
        self.assertEqual(primary["adaptive"]["loss"], 3.375)
        self.assertEqual(primary["adaptive"]["in_band"], 3)
        self.assertEqual(primary["adaptive"]["all_in_band"], 1)
        self.assertEqual(primary["adaptive"]["attempts"], 82)
        rows = self.training["rounds"][1:]
        expected = sum(r["comparison"]["brier_delta"] * r["metrics"]["attempts"] for r in rows) / 82
        self.assertAlmostEqual(primary["brier_delta"], expected)
        for who in referee.PERSONAS:
            self.assertEqual(summary["personas"][who]["matched"]["pairs"], 4)

    def test_generated_log_has_one_measured_entry_per_day(self):
        text = formal.improvement_log(self.training)
        self.assertIn("Mean distance was unchanged.", text)
        self.assertEqual(len(re.findall(r"^#", text, re.M)), 5)
        intro, *entries = text.split("## Round ")
        self.assertIn("82 attempted slots", intro)
        for row, entry in zip(self.training["rounds"], entries, strict=True):
            self.assertTrue(entry.startswith(f"{row['round']} · {row['date']}"))
            self.assertIn(row["update"]["explanation"], entry)
            for result in (row, row["control"]):
                scores = ", ".join(str(result["metrics"]["solved"][who]) for who in referee.PERSONAS)
                self.assertIn(f"**{scores}**", entry)
        self.assertIn("same counts", entries[0])
        self.assertIn("forecast loss", entries[1])
        self.assertIn("unchanged", entries[-1])
        self.assertIn("fifth update", entries[-1])
        self.assertEqual(text, formal.improvement_log(json.loads(canonical(self.training))))

    def test_log_distinguishes_better_and_worse_results(self):
        for direct, indirect, delta, label in ((8, "hidden", -1, "fell"), (4, "easy", 0.5, "rose")):
            with self.subTest(direction=label):
                days = [_edition(i, direct, indirect) for i in range(11, 16)]
                report = formal.train(days, isolated=False)
                self.assertEqual(report["summary"]["matched"]["mean_distance_delta"], delta)
                self.assertIn(f"Mean distance {label}", formal.improvement_log(report))

    def test_all_three_finals_are_sealed_before_play_without_any_new_learning(self):
        before = canonical(self.training)
        with (
            patch.object(formal, "evaluate_one", wraps=formal.evaluate_one) as evaluate,
            patch.object(policy, "update", side_effect=AssertionError("unexpected update")),
            patch.object(policy, "compare", side_effect=AssertionError("unexpected comparison")),
        ):
            report = formal.finals(self.training, self.final_days[::-1], send_date=_SEND, isolated=False)
        self.assertEqual(evaluate.call_count, 3)
        self.assertEqual(canonical(self.training), before)
        self.assertEqual(report, self.final)
        self.assertEqual(report["days"], ["2026-12-16", "2026-12-18", "2026-12-20"])
        self.assertEqual(report["training_days"], self.training["days"])
        self.assertEqual(report["training_digest"], self.training["digest"])
        self.assertEqual(report["initial_state"], self.training["frozen_state"])
        self.assertEqual(report["frozen_state"], self.training["frozen_state"])
        events = self.final_events
        self.assertEqual(
            [(e["event"], e["round"]) for e in events[:3]], [("sealed", 1), ("sealed", 2), ("sealed", 3)]
        )
        self.assertEqual(events[3]["event"], "attempt")
        for i, row in enumerate(report["rounds"], 1):
            self.assertEqual(check(row["puzzle"]), [])
            self.assertEqual(row["puzzle"]["puzzle_id"], f"final-{i}")
            for key in ("control", "comparison", "update"):
                self.assertNotIn(key, row)
            self.assertEqual(row["state_before"], report["frozen_state"])
            self.assertEqual(row["state_after"], report["frozen_state"])
            self.assertEqual(row["choice"]["selection"]["state"], report["frozen_state"])
            self._check_event_stream([e for e in events if e["round"] == i], row, "final")
        summary = report["summary"]
        self.assertEqual(summary["actual_plays"], 9)
        self.assertNotIn("matched", summary)
        self.assertNotIn("control", summary)
        for who, reader in summary["personas"].items():
            solved = [row["metrics"]["solved"][who] for row in report["rounds"]]
            self.assertEqual(reader["solved"], solved)
            self.assertEqual(reader["in_band"], sum(k in (5, 6) for k in solved))

    def test_standalone_default_isolation_agrees_with_cached_play(self):
        state = deepcopy(self.training["frozen_state"])
        with patch.object(referee, "play", wraps=referee.play) as isolated:
            result = formal.evaluate_one(
                self.final_days[1], state, puzzle_id="final-2", seed=77, sample_size=1
            )
        self.assertEqual(isolated.call_count, 3)
        self.assertEqual(result, self.final["rounds"][1])
        result["state_after"]["counts"].clear()
        self.assertEqual(state, self.training["frozen_state"])
        self.assertEqual(result["state_before"], state)

    def test_default_execution_is_isolated_on_every_day(self):
        with patch.object(referee, "play", wraps=referee.play) as play:
            training = formal.train(self.training_days, seed=77, sample_size=1)
            self.assertEqual(play.call_count, 30)
            final = formal.finals(training, self.final_days, send_date=_SEND)
            self.assertEqual(play.call_count, 39)
        self.assertTrue(training["settings"]["isolated"])
        self.assertTrue(final["settings"]["isolated"])
        self.assertEqual(training["rounds"], self.training["rounds"])
        self.assertEqual(final["rounds"], self.final["rounds"])

    def test_changed_final_choice_rejected_before_first_play(self):
        first = self.final_days[0]
        select = first.select
        calls = 0

        def drift(*args, **kwargs):
            nonlocal calls
            calls += 1
            choice = select(*args, **kwargs)
            if calls > 1:
                choice["quality"] += 0.001
            return choice

        with (
            patch.object(first, "select", side_effect=drift),
            patch.object(Edition, "play") as play,
            self.assertRaisesRegex(ValueError, "precommitted"),
        ):
            formal.finals(self.training, self.final_days, send_date=_SEND)
        play.assert_not_called()

    def test_preflight_rejects_bad_dates_and_settings_before_selection(self):
        train = self.training_days
        a, b, c = self.final_days
        with patch.object(Edition, "select") as select:
            for days in (train[:-1], train + [a], [train[0]] * 5):
                with self.assertRaises(ValueError):
                    formal.train(days)
            for change in (
                {"seed": True},
                {"isolated": 1},
                {"sample_size": False},
                {"sample_size": 0},
                {"on_event": 1},
            ):
                with self.subTest(change=change), self.assertRaises(ValueError):
                    formal.train(train, **change)
            for days, send in (
                ([a, b], _SEND),
                ([a, b, c, a], _SEND),
                ([a, a, c], _SEND),
                ([train[0], a, c], _SEND),
                ([a, b, c], "2026-12-22"),
                ([a, b, c], "2026-12-20"),
                ([a, b, c], "20261221"),
                ([a, b, c], "2026-02-31"),
                ([a, b, c], None),
            ):
                with self.subTest(date=send), self.assertRaises(ValueError):
                    formal.finals(self.training, days, send_date=send)
            for puzzle_id in ("", "final-0", "final-4", "final-02", False):
                with self.assertRaises(ValueError):
                    formal.evaluate_one(a, policy.initial_state(), puzzle_id=puzzle_id)
            select.assert_not_called()

    def test_verify_is_offline_and_checks_canonical_json_digest(self):
        with patch.object(Edition, "play", side_effect=AssertionError("unexpected reader")):
            for report in (self.training, self.final):
                restored = json.loads(canonical(report))
                self.assertEqual(restored, report)
                self.assertTrue(formal.verify(restored))
                saved = restored.pop("digest")
                self.assertEqual(saved, digest(restored))
                with self.assertRaisesRegex(ValueError, "digest"):
                    formal.verify(restored)

    def test_tampered_training_is_rejected_before_final_selection_or_log(self):
        altered = deepcopy(self.training)
        altered["rounds"][0]["audits"]["sports_fan"]["attempts"][0]["evidence"] = "edited"
        with patch.object(Edition, "select") as select, self.assertRaisesRegex(ValueError, "digest"):
            formal.finals(altered, self.final_days, send_date=_SEND)
        select.assert_not_called()
        with self.assertRaises(ValueError):
            formal.improvement_log(altered)
        with self.assertRaises(ValueError):
            formal.improvement_log(self.final)

    def test_resealed_false_explanation_is_rejected_without_another_update(self):
        report = deepcopy(self.training)
        report["rounds"][-1]["update"]["explanation"] = "All 24 attempts were correct."
        _reseal(report)
        with (
            patch.object(policy, "update", side_effect=AssertionError("unexpected learning")),
            patch.object(Edition, "select", side_effect=AssertionError("unexpected selection")),
        ):
            with self.assertRaisesRegex(ValueError, "update explanation"):
                formal.verify(report)
            with self.assertRaisesRegex(ValueError, "update explanation"):
                formal.improvement_log(report)
            with self.assertRaisesRegex(ValueError, "update explanation"):
                formal.finals(report, self.final_days, send_date=_SEND)

    def test_recomputed_digest_cannot_mask_inconsistent_training(self):
        changes = (
            ("format", True),
            ("settings.seed", 78),
            ("manifests.2026-12-11.budget", "10"),
            ("initial_state.round", 1),
            ("rounds.0.round", True),
            ("rounds.0.puzzle.words.0.clue", "Changed"),
            ("rounds.0.choice.forecast.sports_fan.expected_distance", 0),
            ("rounds.0.choice.selection.state.round", 1),
            ("rounds.1.control.choice.sample_digest", "a" * 64),
            ("rounds.1.control.state_after.round", 1),
            ("rounds.1.comparison.changed", False),
            ("rounds.2.update.delta.full_direct.0", 88),
            ("rounds.2.update.observations.0.hit", False),
            ("rounds.3.audits.sports_fan.attempts.0.streak", 99),
            ("rounds.3.metrics.skipped", 0),
            ("rounds.4.state_before.round", 3),
            ("rounds.4.update.explanation", "Edited\n## False heading"),
            ("frozen_state.counts.full_direct.0", 1),
            ("summary.matched.pairs", 5),
        )
        for path, value in changes:
            report = deepcopy(self.training)
            field = report
            *parents, last = path.split(".")
            for key in parents:
                field = field[int(key) if isinstance(field, list) else key]
            field[int(last) if isinstance(field, list) else last] = value
            _reseal(report)
            with self.subTest(path=path), self.assertRaises(ValueError):
                formal.verify(report)

    def test_recomputed_digest_cannot_mask_final_state_or_date_changes(self):
        for edit in ("state", "id", "date", "control"):
            report = deepcopy(self.final)
            row = report["rounds"][2]
            if edit == "state":
                row["state_after"]["counts"]["full_direct"][0] += 1
            elif edit == "id":
                row["puzzle"]["puzzle_id"] = "final-2"
            elif edit == "date":
                report["send_date"] = "2026-12-22"
            else:
                row["control"] = {}
            _reseal(report)
            with self.subTest(edit=edit), self.assertRaises(ValueError):
                formal.verify(report)


if __name__ == "__main__":
    unittest.main()
