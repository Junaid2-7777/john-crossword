"""The rate explorer explains recorded decisions without changing them."""

import contextlib
import json
import unittest
from copy import deepcopy
from unittest.mock import Mock, patch

from creator import policy
from engine import decision, jobs
from engine.edition import Edition
from engine.history import History
from tests.test_history import FixtureLibrary


class DecisionTests(unittest.TestCase):
    def setUp(self):
        self.library = FixtureLibrary()
        self.db = self.enterContext(contextlib.closing(History(":memory:")))
        config = jobs.configure({"trials": 2, "refresh": 1, "sample_size": 3, "seed": 42}, self.library)
        self.db.create("demo", config, self.library.identity(config["days"]), jobs.count(config))
        jobs.Session(self.library, self.db, "demo").execute()

    def test_refresh_and_replay_do_not_consume_feedback_from_this_puzzle(self):
        original = self.db.get("demo", detail=True)
        stored = list(self.db.stream("demo"))
        result = decision.inspect(self.library, self.db, "demo", 8)
        row = jobs.resolve(self.library, self.db, "demo", 8)
        book = self.library.edition(row["date"]).for_search(1)
        del row["puzzle"], row["audits"], row["metrics"], row["state_after"], row["update"]
        with patch.object(Edition, "play", side_effect=AssertionError("no new games")):
            self.assertEqual(decision.alternatives(book, row), result)
        self.assertEqual(self.db.get("demo", detail=True), original)
        self.assertEqual(list(self.db.stream("demo")), stored)
        self.assertEqual(json.loads(json.dumps(result)), result)
        self.assertEqual(result["round"], 3)
        learned = row["choice"]
        self.assertEqual(result["picks"][0]["id"], row["control"]["choice"]["id"])
        self.assertEqual(result["picks"][-1]["id"], learned["id"])
        self.assertEqual(result["picks"][-1]["loss"], learned["loss"])
        self.assertEqual(result["sample_digest"], learned["sample_digest"])
        self.assertEqual(len(result["picks"]), 32)
        self.assertEqual(len(result["groups"]), 5)
        self.assertEqual(result["boards"][learned["id"]]["grid"], learned["grid"])
        self.assertEqual(result["boards"][learned["id"]]["words"], learned["words"])

    def test_every_subset_uses_the_recorded_sample_and_no_unobserved_rates(self):
        data = decision.inspect(self.library, self.db, "demo", 2)
        row = jobs.resolve(self.library, self.db, "demo", 2)
        base = policy.initial_state()
        earlier = row["state_before"]["counts"]
        sample = row["choice"]["selection"]
        book = self.library.edition(row["date"])
        for i, group in enumerate(data["groups"]):
            key = group["key"]
            self.assertEqual(group["hits"], earlier[key][0] - base["counts"][key][0])
            self.assertEqual(group["misses"], earlier[key][1] - base["counts"][key][1])
            self.assertEqual(bool(data["enabled"] & 1 << i), group["initial"] != group["used"])
        for mask, pick in enumerate(data["picks"]):
            state = deepcopy(base)
            for i, name in enumerate(policy.CELLS):
                if mask & 1 << i:
                    state["counts"][name] = earlier[name]
            board = book.select(state, seed=sample["seed"], sample_size=sample["sample_size"])
            self.assertEqual(board["sample_digest"], data["sample_digest"])
            self.assertEqual(pick["id"], board["id"])
            self.assertEqual(
                pick["expected"], {p: v["expected_solved"] for p, v in board["forecast"].items()}
            )
        matches = [m for m, v in enumerate(data["picks"]) if v["id"] == row["choice"]["id"]]
        self.assertTrue(data["smallest"])
        self.assertTrue(set(data["smallest"]) <= set(matches))
        self.assertEqual(
            {m.bit_count() for m in data["smallest"]}, {min(m.bit_count() for m in matches)}
        )

    def test_mismatched_provenance_and_altered_endpoint_fail(self):
        row = jobs.resolve(self.library, self.db, "demo", 4)
        book = self.library.edition(row["date"])
        for key in ("manifest_digest", "sample_digest", "id", "loss"):
            with patch.dict(row["choice"], {key: "bad"}), self.assertRaises(ValueError):
                decision.alternatives(book, row)
        with patch.dict(row["control"]["choice"], {"id": "bad"}), self.assertRaises(ValueError):
            decision.alternatives(book, row)
        self.library.fingerprint = "changed"
        with self.assertRaisesRegex(ValueError, "revision"):
            decision.inspect(self.library, self.db, "demo", 4)

    def test_first_round_ongoing_work_and_sealed_evaluation_are_unavailable(self):
        with self.assertRaisesRegex(LookupError, "first puzzle"):
            decision.inspect(self.library, self.db, "demo", 1)
        for kind, status in (
            ("finals", "completed"),
            ("audit", "completed"),
            ("practice", "completed"),
            ("suite", "running"),
            ("training", "paused"),
        ):
            with (
                self.subTest(kind=kind),
                self.assertRaises(LookupError),
                patch.object(jobs, "resolve", side_effect=AssertionError("no hidden replay")),
            ):
                store = Mock()
                store.get.return_value = {"kind": kind, "status": status}
                decision.inspect(self.library, store, "closed", 2)
