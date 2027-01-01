"""Exact order counts on an invented board, using only invented news."""

from __future__ import annotations

import unittest
from copy import deepcopy
from functools import cache
from itertools import permutations
from math import factorial

from engine.order_effect import analyze
from solver import reader, referee

_GRID = [
    "#I#P#####",
    "#N#E#####",
    "#KIT#####",
    "##C######",
    "##EVEREST",
    "#####O###",
    "#####BAG#",
    "#######A#",
    "#######S#",
]
_WORDS = [
    ("1D", 1, 2, "INK", "Indigo pigment"),
    ("2D", 1, 4, "PET", "Cobalt mascot"),
    ("3A", 3, 2, "KIT", "Travel equipment"),
    ("4D", 3, 3, "ICE", "Glacier crystal"),
    ("5A", 5, 3, "EVEREST", "Alpine summit"),
    ("6D", 5, 6, "ROB", "Bandit effort"),
    ("7A", 7, 6, "BAG", "Shopping carrier"),
    ("8D", 7, 8, "GAS", "Fossil vapour"),
]
_IDS = tuple(row[0] for row in _WORDS)
_LIMITS = {"sports_fan": 3, "entertainment_fan": 4, "current_affairs_fan": 6}


def _fixture(visible, *, single=(), rivals=()):
    """Two matching terms are starters. One needs at least one confirmed crossing."""
    words = []
    articles = []
    for name, row, col, answer, clue in _WORDS:
        if name in single:
            clue = clue.split()[-1]
        words.append(
            {
                "id": name,
                "row": row,
                "col": col,
                "direction": "across" if name.endswith("A") else "down",
                "answer": answer,
                "clue": clue,
            }
        )
        if name in visible:
            articles.append({"title": f"{clue} {answer}", "topic": "other"})
    articles.extend({"title": title, "topic": "other"} for title in rivals)
    puzzle = {"grid": list(_GRID), "words": words}
    puzzle["plays"] = [referee.play(puzzle, articles, who, isolated=False)[0] for who in _LIMITS]
    return puzzle, reader.index_reading(referee._reading(articles, "sports_fan"))


def _independent(puzzle, index):
    """Brute-force oracle with literal letters. No bitsets or merged game states."""
    positions, rankings = {}, {}
    answers = {word["id"]: word["answer"] for word in puzzle["words"]}
    for slot in referee._board(puzzle)["slots"]:
        name = slot["id"]
        positions[name] = reader.cells(slot)
        rankings[name] = reader._rank(index, slot["clue"], slot["length"])

    @cache
    def propose(name, pattern):
        return reader._propose(name, pattern, rankings[name])["guess"]

    def replay(order, limit):
        confirmed = {}
        tried = []
        solved = streak = 0
        for name in order:
            cells = positions[name]
            pattern = "".join(confirmed.get(c, ".") for c in cells)
            guess = propose(name, pattern)
            tried.append({"word": name, "guess": guess})
            if guess == answers[name]:
                confirmed.update(zip(cells, guess, strict=True))
                solved += 1
                streak = 0
            else:
                streak += 1
                if streak == limit:
                    return solved, tried, True
        return solved, tried, False

    return replay


class OrderEffectTests(unittest.TestCase):
    def compare(self, puzzle, index, who):
        replay = _independent(puzzle, index)
        scores, stops, attempts = [0] * 9, [0] * 9, [0] * 9
        limit = _LIMITS[who]
        for order in permutations(_IDS):
            solved, tried, stopped = replay(order, limit)
            scores[solved] += 1
            attempts[len(tried)] += 1
            stops[solved] += int(stopped)
        result = analyze(puzzle, who, index, detail=True)
        self.assertEqual(
            (result["scores"], result["stops"], result["attempts"]), (scores, stops, attempts)
        )
        self.assertEqual(result["ceiling"], max(i for i, count in enumerate(scores) if count))
        self.assertEqual(sum(map(len, result["waves"])), result["ceiling"])
        play = next(p for p in puzzle["plays"] if p["persona"] == who)
        self.assertEqual(result["actual"], play["words_solved"])
        witnesses = result.pop("witnesses")
        self.assertEqual(set(witnesses), {str(i) for i, count in enumerate(scores) if count})
        for score, witness in witnesses.items():
            self.assertCountEqual(witness["order"], _IDS)
            self.assertEqual(
                replay(witness["order"], limit),
                (int(score), witness["attempts"], witness["gave_up"]),
            )
        self.assertEqual(result, analyze(puzzle, who, index))
        return result

    def test_all_orders_for_every_reader_with_multiple_crossing_layers(self):
        # KIT has no evidence, but all three of its letters can be crossed.
        puzzle, index = _fixture(set(_IDS) - {"3A"}, single=_IDS[4:])
        for who in _LIMITS:
            with self.subTest(reader=who):
                result = self.compare(puzzle, index, who)
                if who == "sports_fan":
                    self.assertTrue(all(result["scores"]))  # Covers 0 through 8 in one distribution.
                self.assertEqual(result["first_wave"], 3)
                self.assertEqual(
                    result["waves"], [["1D", "2D", "4D"], ["3A", "5A"], ["6D"], ["7A"], ["8D"]]
                )

    def test_reordering_can_resolve_ties_and_prevent_confident_wrong_guesses(self):
        puzzle, index = _fixture(
            {"1D", "3A"},
            rivals=("Indigo pigment ION", "Cobalt mascot PEA", "Cobalt mascot pet"),
        )
        replay = _independent(puzzle, index)
        solved, tried, stopped = replay(_IDS, 3)
        self.assertEqual([t["guess"] for t in tried[:3]], ["", "PEA", "KIT"])
        # A specific legal attempt order is checked even when it differs from
        # the normal priority rule. A wrong letter never carries across.
        puzzle["plays"][0].update(attempts=tried, gave_up=stopped, words_solved=solved)
        result = self.compare(puzzle, index, "sports_fan")
        self.assertEqual(result["waves"], [["3A"], ["1D", "2D"]])
        self.assertEqual((result["actual"], result["ceiling"]), (1, 3))

    def test_crossing_recovers_a_match_outside_the_displayed_alternatives(self):
        rivals = tuple("Indigo pigment " + word for word in ("AXE", "BOB", "COD", "DEW", "ELF"))
        puzzle, index = _fixture({"1D", "3A"}, rivals=rivals)
        ranked = reader._rank(index, "Indigo pigment", 3)
        self.assertEqual(ranked[5].word, "INK")
        self.assertEqual(reader._propose("1D", "...", ranked)["guess"], "")
        result = self.compare(puzzle, index, "entertainment_fan")
        self.assertEqual(result["waves"], [["3A"], ["1D"]])

    def test_hidden_body_cannot_affect_the_wrong_reader(self):
        puzzle, _ = _fixture([])
        news = [{"topic": "sports", "title": "Morning digest", "body": "Indigo pigment INK."}]
        puzzle["plays"] = [referee.play(puzzle, news, who, isolated=False)[0] for who in _LIMITS]
        for who in _LIMITS:
            index = reader.index_reading(referee._reading(news, who))
            result = analyze(puzzle, who, index)
            self.assertEqual(result["ceiling"], int(who == "sports_fan"))

    def test_no_starter_no_new_letters_and_every_unused_suffix_counts(self):
        puzzle, index = _fixture(_IDS, single=_IDS)
        for who, limit in _LIMITS.items():
            result = analyze(puzzle, who, index, detail=True)
            self.assertEqual((result["actual"], result["first_wave"], result["waves"]), (0, 0, []))
            self.assertEqual(result["scores"], [40320] + [0] * 8)
            self.assertEqual(result["stops"], result["scores"])
            self.assertEqual(result["attempts"][limit], 40320)
            witness = result["witnesses"]["0"]
            self.assertEqual(len(witness["order"]), 8)
            self.assertEqual([a["guess"] for a in witness["attempts"]], [""] * limit)

    def test_giving_up_on_the_eighth_attempt_still_counts_as_a_stop(self):
        for who, limit in _LIMITS.items():
            n = 8 - limit
            puzzle, index = _fixture(_IDS[:n])
            result = analyze(puzzle, who, index, detail=True)
            # Exactly the orders with every hit before every miss have this
            # score AND a final streak of the required length.
            self.assertEqual(result["stops"][n], factorial(n) * factorial(limit))
            self.assertEqual(result["ceiling"], n)
            play = next(p for p in puzzle["plays"] if p["persona"] == who)
            self.assertTrue(play["gave_up"])
            self.assertEqual(len(play["attempts"]), 8)
            play["gave_up"] = False
            with self.assertRaises(ValueError):
                analyze(puzzle, who, index)

    def test_forced_eight_cannot_land_at_five_or_six(self):
        puzzle, index = _fixture(_IDS)
        result = analyze(puzzle, "sports_fan", index, detail=True)
        self.assertEqual((result["ceiling"], result["first_wave"]), (8, 8))
        self.assertEqual(result["scores"], [0] * 8 + [40320])
        self.assertEqual(result["attempts"], result["scores"])
        self.assertFalse(any(result["stops"]))
        self.assertEqual(set(result["witnesses"]), {"8"})

    def test_disallows_incomplete_duplicate_or_tampered_traces(self):
        original, index = _fixture({"1D", "3A"})
        for name, edit in [
            ("unknown", lambda p: p["attempts"][0].update(word="9D")),
            ("twice", lambda p: p["attempts"].append(p["attempts"][0])),
            ("guess", lambda p: p["attempts"][0].update(guess="BAD")),
            ("early", lambda p: p["attempts"].pop()),
            ("late", lambda p: p["attempts"].append({"word": "8D", "guess": ""})),
            ("score", lambda p: p.update(words_solved=8)),
            ("count type", lambda p: p.update(words_solved=2.0)),
            ("stop", lambda p: p.update(gave_up=False)),
            ("flag type", lambda p: p.update(gave_up=1)),
            ("reader", lambda p: p.update(persona="entertainment_fan")),
        ]:
            puzzle = deepcopy(original)
            edit(puzzle["plays"][0])
            with self.subTest(change=name), self.assertRaises(ValueError):
                analyze(puzzle, "sports_fan", index)
        with self.assertRaises(ValueError):
            analyze(original, "sports_fan", reader.index_reading([]))
        with self.assertRaises(ValueError):
            analyze(original, "unknown", index)
        original["words"][0]["answer"] = "ICE"
        with self.assertRaises(ValueError):
            analyze(original, "sports_fan", index)

    def test_no_mutable_state_or_answers_leak_between_analyses(self):
        puzzle, index = _fixture(set(_IDS) - {"3A"}, single=_IDS[4:])
        before = deepcopy(puzzle)
        original = analyze(puzzle, "sports_fan", index, detail=True)
        self.assertEqual(puzzle, before)
        edited = analyze(puzzle, "sports_fan", index, detail=True)
        edited["scores"][0] = -1
        edited["waves"][0].clear()
        edited["witnesses"]["8"]["attempts"].clear()
        puzzle["words"].reverse()
        self.assertEqual(original, analyze(puzzle, "sports_fan", index, detail=True))
