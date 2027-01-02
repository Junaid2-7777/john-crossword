"""A human playing a fixed-rate control must see and grade the same saved board."""

import json
import unittest
from copy import deepcopy
from types import SimpleNamespace
from unittest.mock import patch

from engine import jobs, server
from engine.history import History
from news.edition import digest
from solver.referee import PERSONAS, project
from tests.fixtures.puzzles import fixture
from tests.test_history import FixtureLibrary

SPORT = PERSONAS[0]


def _pair():
    puzzle, articles = fixture()
    control = deepcopy(puzzle)
    # Change a non-crossing letter in 1A, and shorten the free end of 7A.
    control["grid"][0] = "TEAL#####"
    control["grid"][6] = "#####OPA#"
    control["words"][0].update(answer="TEAL", clue="Colour of a lagoon")
    control["words"][-1].update(answer="OPA", clue="Greek exclamation")
    for i, article in enumerate(articles):
        article["id"] = i
        article["topic"] = PERSONAS[i % 3].removesuffix("_fan")

    def side(board, solved):
        moves = [{"word": w["id"], "guess": w["answer"]} for w in board["words"][:solved]]
        moves.extend({"word": w["id"], "guess": ""} for w in board["words"][solved : solved + 3])
        board["plays"] = [{"persona": SPORT, "attempts": moves, "words_solved": solved, "gave_up": True}]
        return {
            "puzzle": board,
            "audits": {p: {"view_hash": digest(project(board, articles, p))} for p in PERSONAS},
        }

    return {**side(puzzle, 0), "control": side(control, 1)}, articles


class ControlPlayTests(unittest.TestCase):
    def setUp(self):
        self.library = FixtureLibrary()
        self.store = History(":memory:")
        self.app = server.App(self.library, self.store)
        self.addCleanup(self.app.close)
        self.detail, articles = _pair()
        self.resolver = self.enterContext(patch.object(jobs, "resolve", return_value=self.detail))
        self.library.day = lambda day: SimpleNamespace(articles={a["id"]: a for a in articles})
        manifest = {"article_ids": [a["id"] for a in articles]}
        self.meta = self.enterContext(
            patch.object(
                self.app,
                "_meta",
                return_value={"manifests": {self.detail["puzzle"]["news_date"]: manifest}},
            )
        )
        self.base = "/api/play/ref-training/4"
        self.control = self.base + "/control"

    def test_mask_clues_and_grades_are_bound_to_one_side(self):
        learning = json.loads(self.app.get(self.base, {}).body)
        fixed = json.loads(self.app.get(self.control, {}).body)
        self.resolver.assert_called_with(self.library, self.store, "ref-training", 4)
        self.assertEqual(set(fixed), {"mask", "date", "slots"})
        self.assertNotEqual(learning["mask"], fixed["mask"])
        self.assertNotEqual(learning["slots"], fixed["slots"])
        self.assertNotIn("answer", json.dumps(fixed))
        self.assertNotIn("TEAL", json.dumps(fixed))
        for path, target in ((self.base, self.detail), (self.control, self.detail["control"])):
            with self.subTest(path=path):
                answers = {w["id"]: w["answer"] for w in target["puzzle"]["words"]}
                result = json.loads(self.app.post(path + "/check", {"entries": answers}).body)
                self.assertTrue(result["complete"])
                shared = self.app.post(path + "/check", {"entries": {"1A": "TEAL"}})
                self.assertEqual(json.loads(shared.body)["matches"], {"1A": path == self.control})

    def test_control_reading_requires_the_control_view_hash_for_each_persona(self):
        for who in PERSONAS:
            a, b = [
                json.loads(self.app.get(path + "/reading", {"reader": who}).body)
                for path in (self.base, self.control)
            ]
            self.assertEqual(a["reading"], b["reading"])
            self.assertNotEqual(a["view_hash"], b["view_hash"])
            self.assertEqual(b["view_hash"], self.detail["control"]["audits"][who]["view_hash"])
            self.assertEqual(set(b), {"reading", "view_hash"})
        self.detail["control"]["audits"][SPORT]["view_hash"] = self.detail["audits"][SPORT]["view_hash"]
        with self.assertRaisesRegex(ValueError, "differs"):
            self.app.get(self.control + "/reading", {"reader": SPORT})

    def test_challenge_scores_and_final_comparison_use_only_the_requested_side(self):
        body = {"persona": SPORT, "attempts": [{"word": "1A", "guess": "TEAL"}]}
        first = json.loads(self.app.post(self.control + "/challenge", body).body)
        self.assertEqual(first["solved"], 1)
        self.assertIsNone(first["comparison"])
        body["attempts"].extend({"word": key, "guess": ""} for key in ("1D", "2D", "3D"))
        final = json.loads(self.app.post(self.control + "/challenge", body).body)
        self.assertEqual(final["comparison"]["solved"], 1)
        self.assertEqual(final["comparison"]["attempts"], final["attempts"])
        with self.assertRaisesRegex(ValueError, "miss limit"):
            self.app.post(self.base + "/challenge", body)
        body["attempts"].pop()
        adaptive = json.loads(self.app.post(self.base + "/challenge", body).body)
        self.assertEqual(adaptive["solved"], 0)
        self.assertEqual(adaptive["comparison"]["solved"], 0)

    def _requests(self):
        return (
            lambda: self.app.get(self.control, {}),
            lambda: self.app.get(self.control + "/reading", {"reader": SPORT}),
            lambda: self.app.post(self.control + "/check", {"entries": {}}),
            lambda: self.app.post(self.control + "/challenge", {"persona": SPORT, "attempts": []}),
        )

    def test_unavailable_control_never_falls_back_to_the_learner(self):
        del self.detail["control"]
        for request in self._requests():
            with self.assertRaisesRegex(LookupError, "no control"):
                request()
        self.assertEqual(self.app.get(self.base, {}).status, 200)

    def test_mismatched_dates_and_excluded_references_are_rejected(self):
        self.detail["control"]["puzzle"]["news_date"] = "2026-12-15"
        for request in self._requests():
            with self.assertRaisesRegex(ValueError, "different news dates"):
                request()
        self.resolver.reset_mock()
        self.app.included = set()
        for request in self._requests():
            with self.assertRaisesRegex(LookupError, "unavailable"):
                request()
        self.resolver.assert_not_called()

    def test_control_rejects_invalid_parameters_and_unknown_paths(self):
        for query in ({}, {"reader": "all"}, {"reader": SPORT, "answer": "1"}):
            with self.assertRaises(ValueError):
                self.app.get(self.control + "/reading", query)
        for body in ({"entries": {"1A": "tea"}}, {"entries": {"7A": "OPAL"}}, {"extra": 1}):
            with self.assertRaises(ValueError):
                self.app.post(self.control + "/check", body)
        with self.assertRaises(ValueError):
            self.app.post(self.control + "/challenge", {"persona": SPORT})
        with self.assertRaises(LookupError):
            self.app.get(self.control + "/control", {})


class SavedControlTests(unittest.TestCase):
    def test_construction_reconstructs_refresh_and_refuses_stale_or_absent_control(self):
        lib, store = FixtureLibrary(), History(":memory:")
        app = server.App(lib, store)
        self.addCleanup(app.close)
        for name, spec in (
            ("paired", {"trials": 2, "seed": 12, "sample_size": 2, "refresh": 1}),
            ("solo", {"kind": "practice", "day": lib.days[0], "sample_size": 2}),
        ):
            config = jobs.configure(spec, lib)
            store.create(name, config, lib.identity(config["days"]), jobs.count(config))
            jobs.Session(lib, store, name).execute()
        writes = store.db.total_changes
        single = "/api/runs/solo/rounds/1"
        self.assertEqual(len(json.loads(app.get(single + "/placements", {}).body)["steps"]), 8)
        with self.assertRaisesRegex(LookupError, "no control"):
            app.get(single + "/control/placements", {})
        for pos in (2, 9):
            row = jobs.resolve(lib, store, "paired", pos)
            for path, choice in (("", row["choice"]), ("/control", row["control"]["choice"])):
                url = f"/api/runs/paired/rounds/{pos}{path}/placements"
                saved = json.loads(app.get(url, {}).body)
                self.assertEqual(saved["manifest_digest"], choice["manifest_digest"])
                self.assertEqual(saved["layout_id"], choice["layout_id"])
                self.assertCountEqual(
                    (v["word"] for v in saved["steps"]), (w["id"] for w in choice["words"])
                )
        lib.fingerprint = "old-version"
        with self.assertRaisesRegex(ValueError, "original revision"):
            app.get(single + "/placements", {})
        self.assertEqual(writes, store.db.total_changes)

    def test_actual_synthetic_suite_and_changed_identity(self):
        library, store = FixtureLibrary(), History(":memory:")
        app = server.App(library, store)
        self.addCleanup(app.close)
        config = jobs.configure({"trials": 1, "seed": 42, "sample_size": 3}, library)
        store.create("demo", config, library.identity(config["days"]), jobs.count(config))
        jobs.Session(library, store, "demo").execute()
        library.day = lambda day: SimpleNamespace(
            articles={a["id"]: a for a in library.edition(day).articles}
        )
        writes = store.db.total_changes
        for position in (1, 4):
            path = f"/api/play/demo/{position}/control"
            target = jobs.resolve(library, store, "demo", position)["control"]
            puzzle = target["puzzle"]
            game = json.loads(app.get(path, {}).body)
            self.assertEqual(game["slots"], project(puzzle, [], SPORT)["slots"])
            for play in puzzle["plays"]:
                who = play["persona"]
                reading = json.loads(app.get(path + "/reading", {"reader": who}).body)
                self.assertEqual(reading["view_hash"], target["audits"][who]["view_hash"])
                body = {"persona": who, "attempts": play["attempts"]}
                reply = json.loads(app.post(path + "/challenge", body).body)
                self.assertEqual(reply["attempts"], reply["comparison"]["attempts"])
        library.fingerprint = "changed"
        with self.assertRaisesRegex(ValueError, "changed"):
            app.get("/api/play/demo/4/control", {})
        self.assertEqual(store.db.total_changes, writes)
