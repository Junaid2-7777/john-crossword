"""A decision may see earlier guesses only. Sensitivity estimates never play or train."""

import json
import unittest
from collections import Counter
from contextlib import closing
from copy import deepcopy
from unittest.mock import Mock, patch

from creator import policy
from engine import feedback, formal, history, jobs
from engine.edition import Edition
from tests.test_history import FixtureLibrary
from tools import feedback_audit
from tools.benchmark_study import _evidence


class FeedbackTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.library = FixtureLibrary()
        cls.training = formal.train(list(cls.library.editions.values()), isolated=False)
        cls.train_rows = [{"header": history.header(r), **r} for r in cls.training["rounds"]]

    def setUp(self):
        self.db = self.enterContext(closing(history.History(":memory:")))

    def _write(self):
        config = {
            "kind": "training",
            "days": self.library.days,
            "budget": "full",
            "trials": 1,
            "seed": 0,
        }
        self.db.create("test", config, self.library.fingerprint, 5)
        for row in self.training["rounds"]:
            self.db.add("test", row, elapsed=0)
        self.db.finish("test", elapsed=0, summary=self.training["summary"], report=self.training)

    def _compare(self, result, original, book):
        selection = original["choice"]["selection"]
        self.assertEqual(result["sample_digest"], original["choice"]["sample_digest"])
        visited = set()

        def check(state, expected):
            chosen = book.select(state, seed=selection["seed"], sample_size=selection["sample_size"])
            self.assertEqual(chosen["id"], expected["id"])
            visited.add(chosen["id"])
            self.assertEqual(chosen["loss"], expected["loss"])
            self.assertEqual(chosen["sample_digest"], result["sample_digest"])
            self.assertEqual(result["boards"][chosen["id"]]["words"], chosen["words"])
            self.assertEqual(
                expected["expected"],
                {k: v["expected_solved"] for k, v in chosen["forecast"].items()},
            )

        states = result["checkpoints"]
        self.assertEqual(len(states), original["round"])
        self.assertEqual(states[0]["pick"]["id"], original["control"]["choice"]["id"])
        self.assertEqual(states[-1]["state"], original["state_before"])
        self.assertEqual(states[-1]["pick"]["id"], original["choice"]["id"])
        cumulative = Counter()
        state = policy.initial_state()
        for k, point in enumerate(states):
            for move in point["attempts"]:
                hit = move["guess"] == move["answer"]
                self.assertEqual(move["hit"], hit)
                self.assertEqual(move["blank"], not move["guess"])
                cumulative[move["cell"], hit] += 1
                state["counts"][move["cell"]][int(not hit)] += 1
            state["round"] = k
            self.assertEqual(point["state"], state)
            check(state, point["pick"])
            self.assertEqual(sum(item["count"] for item in point["omissions"]), sum(cumulative.values()))
            self.assertEqual({(r["cell"], r["hit"]): r["count"] for r in point["omissions"]}, cumulative)
            for change in point["omissions"]:
                reduced = deepcopy(state)
                pair = reduced["counts"][change["cell"]]
                pair[int(not change["hit"])] -= 1
                self.assertEqual(change["rate"], pair[0] / sum(pair))
                check(reduced, change["pick"])
        self.assertEqual(set(result["boards"]), visited)
        self.assertEqual(result, json.loads(json.dumps(result)))

    def test_training_each_attempt_reproduces_and_reaches_the_exact_checkpoint(self):
        self._write()
        before = self.db.get("test", detail=True)
        with patch.object(Edition, "play", side_effect=AssertionError("no new play")):
            result = feedback.inspect(self.library, self.db, "test", 5)
        self.assertEqual(self.db.get("test", detail=True), before)
        self.assertEqual(list(self.db.stream("test")), self.training["rounds"])
        self._compare(result, self.train_rows[-1], self.library.edition(self.library.days[-1]))
        prior, *points = result["checkpoints"]
        self.assertFalse(prior["attempts"])
        self.assertFalse(prior["omissions"])
        self.assertIsNone(prior["date"])
        self.assertEqual(prior["skipped"], 0)
        for point, row in zip(points, self.train_rows[:4], strict=True):
            self.assertEqual(point["date"], row["date"])
            self.assertEqual(point["position"], row["round"])
            self.assertEqual(point["skipped"], row["metrics"]["skipped"])
            self.assertEqual(point["state"], row["state_after"])
            words = {word["id"]: word for word in row["puzzle"]["words"]}
            for move in point["attempts"]:
                original = row["audits"][move["persona"]]["attempts"][move["step"] - 1]
                self.assertEqual(move["word"], original["word"])
                self.assertEqual(move["guess"], original["guess"])
                self.assertEqual(move["clue"], words[move["word"]]["clue"])

    def test_target_scores_and_previous_control_are_not_needed(self):
        previous = deepcopy(self.train_rows[:3])
        for r in previous:
            del r["control"], r["metrics"], r["audits"], r["comparison"]
        target = self.train_rows[3]
        stripped = {
            "choice": target["choice"],
            "control": {"choice": target["control"]["choice"]},
            "state_before": target["state_before"],
            "header": {
                k: target["header"][k] for k in ("date", "trial", "round", "position", "choice_id")
            },
        }
        book = self.library.edition(target["date"])
        with patch.object(Edition, "play", side_effect=AssertionError("no new play")):
            result = feedback.trace(book, previous, stripped)
        self.assertEqual(result, feedback.trace(book, self.train_rows[:3], target))
        self._compare(result, target, book)

    def test_matching_sample_and_only_one_practice_trial_after_a_refresh(self):
        config = jobs.configure({"trials": 2, "refresh": 1, "sample_size": 3, "seed": 42}, self.library)
        self.db.create("suite", config, self.library.fingerprint, jobs.count(config))
        jobs.Session(self.library, self.db, "suite").execute()
        row = jobs.resolve(self.library, self.db, "suite", 9)
        book = self.library.edition(row["date"]).for_search(1)
        with patch.object(self.db, "one", wraps=self.db.one) as read:
            result = feedback.inspect(self.library, self.db, "suite", 9)
        self.assertEqual([c.args[1] for c in read.call_args_list], [6, 7, 8, 9])
        self.assertEqual(result["trial"], 2)
        self.assertEqual(result["position"], 9)
        self.assertEqual([c["position"] for c in result["checkpoints"]], [None, 6, 7, 8])
        self._compare(result, row, book)

    def test_wrong_history_control_or_selected_choice_is_detected(self):
        for change in ("skip", "trial", "move", "before", "loss", "initial", "sample", "checkpoint"):
            first, second, third, target = deepcopy(self.train_rows[:4])
            previous = [first, second, third]
            match change:
                case "skip":
                    previous.pop(1)
                case "trial":
                    first["header"]["trial"] += 1
                case "move":
                    second["update"]["observations"].pop()
                case "before":
                    second["state_before"]["round"] = 0
                case "loss":
                    target["choice"]["loss"] += 1
                case "initial":
                    target["control"]["choice"]["id"] = "invalid"
                case "sample":
                    target["choice"]["sample_digest"] = "invalid"
                case "checkpoint":
                    target["state_before"]["round"] = 4
            with self.subTest(change=change), self.assertRaises(ValueError):
                feedback.trace(self.library.edition(target["date"]), previous, target)

    def test_first_round_out_of_range_closed_runs_and_changed_revision(self):
        self._write()
        for position in (-1, 0, 1, 6, 8):
            with self.subTest(position=position), self.assertRaises(LookupError):
                feedback.inspect(self.library, self.db, "test", position)
        for kind, status in (
            ("training", "running"),
            ("suite", "cancelled"),
            ("practice", "completed"),
            ("audit", "completed"),
            ("finals", "completed"),
        ):
            store = Mock()
            store.get.return_value = {"kind": kind, "status": status}
            with self.subTest(kind=kind), self.assertRaises(LookupError):
                feedback.inspect(self.library, store, "closed", 3)
            store.one.assert_not_called()
        with patch.object(self.library, "fingerprint", "different"), self.assertRaises(ValueError):
            feedback.inspect(self.library, self.db, "test", 5)

    def test_full_audit_recounts_each_actual_attempt_and_keeps_recurring_choices(self):
        with patch.object(Edition, "play", side_effect=AssertionError("no new play")):
            report = feedback_audit.build(self.library, self.training)
        decisions = report["decisions"]
        self.assertEqual([r["round"] for r in decisions], [2, 3, 4, 5])
        for i, item in enumerate(decisions, 1):
            self.assertEqual(len(item["selections"]), i + 1)
            self.assertEqual(item["selections"][-1]["id"], self.train_rows[i]["choice"]["id"])
            tested = sum(
                len(play["attempts"]) for row in self.train_rows[:i] for play in row["puzzle"]["plays"]
            )
            self.assertEqual(tested, item["tested"])
            self.assertTrue(item["smallest"])
        for key, value in report["overall"].items():
            self.assertEqual(sum(r[key] for r in decisions), value)
            self.assertEqual(sum(r[key] for r in report["groups"].values()), value)
            self.assertEqual(sum(r[key] for r in report["outcomes"].values()), value)
        self.assertIn("Back to control", feedback_audit.markdown(report))
        self.assertEqual(_evidence("feedback_audit", report)["result"], report)
        path = {"selections": [{"id": x} for x in "XYXZX"]}
        self.assertEqual(feedback_audit._path(path), "A → B → A → C → A")

    def test_recount_catches_altered_omission_even_if_profile_counts_agree(self):
        earlier, target = self.train_rows[:2], self.train_rows[2]
        book = self.library.edition(target["date"])
        last = feedback.trace(book, earlier, target)["checkpoints"][-1]
        last["omissions"][0]["pick"]["loss"] += 1
        with self.assertRaisesRegex(ValueError, "actual outcome"):
            feedback_audit._confirm(book, earlier, target, last)
        last["omissions"].pop()
        with self.assertRaisesRegex(ValueError, "attempted slots"):
            feedback_audit._confirm(book, earlier, target, last)
