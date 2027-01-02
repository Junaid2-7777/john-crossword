"""Personal attempts use an existing puzzle and never open an experiment journal."""

import json
import unittest
from copy import deepcopy
from unittest.mock import patch

from creator.validation import LIMITS
from engine import challenge, jobs, server
from engine.history import History
from solver.referee import PERSONAS
from tests.fixtures.puzzles import fixture
from tests.test_history import FixtureLibrary

SPORT, ARTS, AFFAIRS = PERSONAS


def _guess(word, guess=""):
    return {"word": word, "guess": guess}


class ChallengeTests(unittest.TestCase):
    def setUp(self):
        self.puzzle, _ = fixture()
        self.correct = [_guess(w["id"], w["answer"]) for w in self.puzzle["words"]]
        self.blanks = [_guess(a["word"]) for a in self.correct]
        # Include one extra internal field. A reply must reconstruct its own public values.
        self.puzzle["plays"] = [
            {
                "persona": who,
                "words_solved": hits,
                "gave_up": True,
                "attempts": [
                    {**a, "internal": "hidden"}
                    for a in self.correct[:hits] + self.blanks[hits : hits + LIMITS[who]]
                ],
            }
            for hits, who in enumerate(PERSONAS)
        ]

    def grade(self, attempts, who=SPORT):
        return challenge.grade(self.puzzle, {"persona": who, "attempts": attempts})

    def test_incomplete_prefix_returns_only_the_personal_attempts_and_counts(self):
        del self.puzzle["plays"]  # A partial game must not need access to any saved reader.
        self.assertEqual(
            self.grade([]),
            {
                "limit": 3,
                "gave_up": False,
                "complete": False,
                "attempts": [],
                "streak": 0,
                "solved": 0,
                "comparison": None,
            },
        )
        moves = [_guess("1D", "MISS"), _guess("3D"), _guess("1A", "TEAM")]
        initial = deepcopy(moves)
        # An incorrect entry at the crossing must not lock its wrong letter.
        result = self.grade(moves)
        self.assertEqual(moves, initial)
        self.assertEqual(result["streak"], 0)
        self.assertEqual(result["solved"], 1)
        self.assertFalse(result["complete"])
        self.assertEqual(result["attempts"], [{**a, "hit": i == 2} for i, a in enumerate(moves)])
        self.assertIsNone(result["comparison"])
        self.assertNotIn("TIME", json.dumps(result))
        self.assertEqual(self.grade([])["solved"], 0)

    def test_only_hits_lock_crossings_and_a_blank_remains_legal(self):
        hit = _guess("1A", "TEAM")
        for word, guess in (("1D", "MISS"), ("2D", "MILK")):
            with self.subTest(word=word), self.assertRaisesRegex(ValueError, "confirmed"):
                self.grade([hit, _guess(word, guess)])
        self.assertEqual(self.grade([hit, _guess("1D", "TREE")])["streak"], 1)
        self.assertEqual(self.grade([hit, _guess("1D")])["streak"], 1)
        self.assertEqual(self.grade([hit, _guess("2D", "APEX")])["solved"], 2)

    def test_all_three_thresholds_and_exact_comparison_projection(self):
        for hits, who in enumerate(PERSONAS):
            limit = LIMITS[who]
            with self.subTest(who=who):
                self.assertFalse(self.grade(self.blanks[: limit - 1], who)["complete"])
                result = self.grade(self.blanks[:limit], who)
                self.assertEqual(result["limit"], limit)
                self.assertEqual(result["streak"], limit)
                self.assertTrue(result["gave_up"])
                self.assertTrue(result["complete"])
                self.assertEqual(
                    result["comparison"],
                    {
                        "solved": hits,
                        "gave_up": True,
                        "attempts": [
                            *({**a, "hit": True} for a in self.correct[:hits]),
                            *({**a, "hit": False} for a in self.blanks[hits : hits + limit]),
                        ],
                    },
                )
                with self.assertRaisesRegex(ValueError, "miss limit"):
                    self.grade(self.blanks[:limit] + [self.correct[limit]], who)

    def test_stop_on_eighth_guess_is_distinct_from_exhausting_the_grid(self):
        for who, limit in LIMITS.items():
            for misses in (0, limit - 1, limit):
                moves = self.correct[: 8 - misses] + self.blanks[8 - misses :]
                with self.subTest(who=who, misses=misses):
                    result = self.grade(moves, who)
                    self.assertTrue(result["complete"])
                    self.assertEqual(result["gave_up"], misses == limit)
                    self.assertEqual(result["solved"], 8 - misses)
                    self.assertEqual(result["streak"], misses)
                    self.assertIsNotNone(result["comparison"])

    def test_bad_input_and_untrusted_hit_flags_are_rejected(self):
        for attempts in (
            None,
            False,
            {},
            "1A",
            [None],
            [1],
            [{}],
            [{"word": "1A"}],
            [{"word": "1A", "guess": "MISS", "hit": True}],
            [_guess(None)],
            [_guess([])],
            [_guess("99A")],
            [self.correct[0], self.blanks[0]],
            self.correct * 2,
            *(
                [_guess("1A", value)]
                for value in (None, {}, [], 2, "team", "TEA", "TEAMS", "TÉAM", "T AM")
            ),
        ):
            with self.subTest(attempts=attempts), self.assertRaises(ValueError):
                self.grade(attempts)
        for who in (None, 0, [], "sports", "unknown"):
            with self.subTest(who=who), self.assertRaises(ValueError):
                self.grade([], who)
        for body in (
            None,
            {},
            {"persona": ARTS},
            {"attempts": []},
            {"persona": SPORT, "attempts": [], "solved": 8},
        ):
            with self.subTest(body=body), self.assertRaises(ValueError):
                challenge.grade(self.puzzle, body)

    def test_comparison_refuses_a_corrupt_missing_or_duplicate_play(self):
        play = self.puzzle["plays"][0]
        for plays in ([], [play, play], [{**play, "words_solved": 1}]):
            with self.subTest(plays=plays), self.assertRaises(ValueError):
                challenge.grade(
                    {**self.puzzle, "plays": plays}, {"persona": SPORT, "attempts": self.correct}
                )

    def test_route_looks_up_the_exact_position_and_does_not_mutate_the_saved_puzzle(self):
        app = server.App(FixtureLibrary(), History(":memory:"))
        self.addCleanup(app.close)
        before = deepcopy(self.puzzle)
        path = "/api/play/ref-practice-full-10000/1234/challenge"
        body = {"persona": ARTS, "attempts": [_guess("1D", "MISS")]}
        with patch.object(jobs, "resolve", return_value={"puzzle": self.puzzle}) as resolve:
            reply = app.post(path, body)
            resolve.assert_called_once_with(app.library, app.store, "ref-practice-full-10000", 1234)
            self.assertEqual(json.loads(reply.body), self.grade(body["attempts"], ARTS))
            self.assertNotIn("TIME", reply.body.decode())
            self.assertEqual(self.puzzle, before)
            self.assertEqual(app.store.runs(), [])

    def test_saved_synthetic_job_replays_its_own_trace_without_writes(self):
        lib = FixtureLibrary()
        store = History(":memory:")
        app = server.App(lib, store)
        self.addCleanup(app.close)
        cfg = jobs.configure({"trials": 1, "sample_size": 3, "seed": 42}, lib)
        store.create("synthetic", cfg, lib.identity(cfg["days"]), jobs.count(cfg))
        jobs.Session(lib, store, "synthetic").execute()
        before = store.get("synthetic", detail=True)
        writes = store.db.total_changes
        for position in (1, 5):
            puzzle = jobs.resolve(lib, store, "synthetic", position)["puzzle"]
            path = f"/api/play/synthetic/{position}/challenge"
            for play in puzzle["plays"]:
                body = {"persona": play["persona"], "attempts": play["attempts"]}
                result = json.loads(app.post(path, body).body)
                self.assertTrue(result["complete"])
                self.assertEqual(result["solved"], play["words_solved"])
                self.assertEqual(result["gave_up"], play["gave_up"])
                self.assertEqual(
                    result["comparison"], {k: result[k] for k in ("solved", "gave_up", "attempts")}
                )
        self.assertEqual(store.db.total_changes, writes)
        self.assertEqual(store.get("synthetic", detail=True), before)
