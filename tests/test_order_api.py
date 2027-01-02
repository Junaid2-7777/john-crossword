"""Clue-order inspection is limited to one already played side and original reading."""

import json
import unittest
from copy import deepcopy
from types import SimpleNamespace
from unittest.mock import patch

from engine import jobs, server
from engine.history import History
from solver import referee
from tests.fixtures.puzzles import fixture
from tests.test_history import FixtureLibrary


class SavedOrderTests(unittest.TestCase):
    def setUp(self):
        lib = FixtureLibrary()
        self.app = server.App(lib, History(":memory:"))
        self.addCleanup(self.app.close)
        board, articles = fixture()
        day = board["news_date"]
        self.available = {str(i): story for i, story in enumerate(articles)}
        self.ids = list(self.available)
        self.available["excluded"] = {"topic": "sports", "title": "Other", "body": "Private"}
        lib.day = lambda date: SimpleNamespace(articles=self.available)
        self.enterContext(
            patch.object(
                self.app,
                "_meta",
                return_value={"manifests": {day: {"article_ids": self.ids}}},
            )
        )

        def result(puzzle):
            plays, audits = [], {}
            for name in referee.PERSONAS:
                play, audit = referee.play(puzzle, articles, name, isolated=False)
                plays.append(play)
                audits[name] = audit
            return {"puzzle": {**puzzle, "plays": plays}, "audits": audits}

        control = deepcopy(board)
        for word in control["words"]:
            word["clue"] = "Overcast voyage"
        self.row = {**result(board), "control": result(control)}
        self.resolver = self.enterContext(patch.object(jobs, "resolve", return_value=self.row))
        self.path = "/api/runs/ref-training/rounds/1"

    def test_actual_records_and_controls_use_their_own_board(self):
        before = deepcopy(self.row)
        with patch.object(referee, "play", side_effect=AssertionError("No new player")):
            for prefix, side in (("", self.row), ("/control", self.row["control"])):
                for play in side["puzzle"]["plays"]:
                    who = play["persona"]
                    data = json.loads(self.app.get(self.path + prefix + "/order/" + who, {}).body)
                    self.assertEqual(data["actual"], play["words_solved"])
                    self.assertEqual(sum(data["scores"]), 40_320)
                    self.assertIn(str(data["actual"]), data["witnesses"])
                    if prefix:
                        self.assertEqual(data["scores"][0], 40_320)
                    else:
                        self.assertEqual(data["scores"][8], 40_320)
        self.assertEqual(self.row, before)

    def test_order_cannot_change_or_recover_hidden_inputs(self):
        path = self.path + "/order/sports_fan"
        recorded = self.app.get(path, {}).body
        self.available["excluded"]["title"] = "Another excluded headline"
        self.available["0"]["body"] = "Headline-only hidden text"
        self.assertEqual(recorded, self.app.get(path, {}).body)
        self.ids.append("excluded")
        with self.assertRaisesRegex(ValueError, "reader input"):
            self.app.get(path, {})
        self.ids.pop()
        self.row["audits"]["sports_fan"]["board_hash"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "board"):
            self.app.get(path, {})

    def test_unknown_reader_filters_unavailable_control_and_challenge(self):
        with self.assertRaises(ValueError):
            self.app.get(self.path + "/order/nobody", {})
        with self.assertRaises(ValueError):
            self.app.get(self.path + "/order/sports_fan", {"budget": "full"})
        self.resolver.assert_not_called()
        self.row.pop("control")
        with self.assertRaisesRegex(LookupError, "control"):
            self.app.get(self.path + "/control/order/sports_fan", {})
        with self.assertRaises(LookupError):
            self.app.get("/api/play/ref-training/1/order/sports_fan", {})

    def test_only_the_archived_slot_attempts_and_true_score_are_accepted(self):
        self.row["puzzle"]["plays"][0]["words_solved"] = 1
        with self.assertRaises(ValueError):
            self.app.get(self.path + "/order/" + referee.PERSONAS[0], {})
