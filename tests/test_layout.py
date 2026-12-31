"""Synthetic search, diversity, fallback and organizer-checker regression tests."""

import json
import random
import string
import unittest
from collections import Counter
from pathlib import Path

from creator.layout import _prepare, _Search, generate, scan
from creator.validation import CORE_TOPICS, LIMITS, validate
from init.check_puzzle import check

CHAIN = [
    "TEAM#####",
    "I#P#I####",
    "M#EASY###",
    "E#X#L#S##",
    "####ECHO#",
    "######I##",
    "#####OPAL",
    "#########",
    "#########",
]
CHAIN_WORDS = ["TEAM", "TIME", "APEX", "ISLE", "EASY", "SHIP", "ECHO", "OPAL"]


def candidates(answers):
    return [
        {
            "answer": answer,
            "article_id": i,
            "event_id": f"story-{i}",
            "topic": CORE_TOPICS[i % 3],
            "quality": 0.95,
            "variants": [{"clue": f"Q {i}", "cue": "direct", "quality": 0.95}],
        }
        for i, answer in enumerate(answers)
    ]


def synthetic(size, seed=117):
    """Generate repeatable nonsense strings. Never touches article data."""
    rng = random.Random(seed)
    answers = {}
    while len(answers) < size:
        answer = "".join(rng.choices(string.ascii_uppercase, k=rng.randint(3, 9)))
        answers[answer] = None
    pool = candidates(answers)
    for entry in pool:
        entry["quality"] = rng.uniform(0.65, 1)
    return pool


def wire(grid, words, index):
    """Construct a complete fictional artifact with perfect plays in row order."""
    day = "2000-02-29"
    records = []
    for slot in words:
        candidate = index[slot["answer"]]
        records.append(
            {
                **slot,
                "topic": candidate["topic"],
                "clue": candidate["variants"][0]["clue"],
                "source": {
                    "title": f"Fixture {candidate['article_id']}",
                    "published_date": day,
                    "url": f"https://example.org/fixture/{candidate['article_id']}",
                },
            }
        )
    return {
        "puzzle_id": "test-only",
        "news_date": day,
        "grid": grid,
        "words": records,
        "plays": [
            {
                "persona": who,
                "words_solved": 8,
                "gave_up": False,
                "attempts": [{"word": w["id"], "guess": w["answer"]} for w in records],
            }
            for who in LIMITS
        ],
    }


class ScannerTests(unittest.TestCase):
    def test_shared_number_and_order(self):
        words = scan(CHAIN)
        self.assertEqual([w["id"] for w in words], "1A 1D 2D 3D 4A 5D 6A 7A".split())
        self.assertEqual([w["answer"] for w in words], CHAIN_WORDS)
        self.assertEqual(sum(9 - row.count("#") for row in CHAIN), 25)

    def test_valid_transposition_and_translation(self):
        transposed = ["".join(column) for column in zip(*CHAIN, strict=True)]
        self.assertEqual(scan(transposed)[0]["answer"], "TIME")
        shifted = ["#########", *CHAIN[:-1]]
        self.assertEqual(scan(shifted), [{**w, "row": w["row"] + 1} for w in scan(CHAIN)])

    def test_bad_grids(self):
        for grid in (
            CHAIN[:-1],
            ["########", *CHAIN[1:]],
            ["tEAM#####", *CHAIN[1:]],
            ["ΤEAM#####", *CHAIN[1:]],
            ["#########"] * 9,
            [*CHAIN[:-1], "AM#######"],
            [*CHAIN[:-1], "XYZ######"],
            [*CHAIN[:-1], "########X"],
            [CHAIN[0], "I#P#IZ###", *CHAIN[2:]],
        ):
            with self.subTest(grid=grid), self.assertRaises(ValueError):
                scan(grid)

    def test_disallow_repeated_spelling_despite_distinct_ids(self):
        grid = ["TIME#####", *CHAIN[1:]]
        words = scan(grid)
        index = {c["answer"]: c for c in candidates(w["answer"] for w in words)}
        with self.assertRaisesRegex(ValueError, "duplicate answer"):
            validate(wire(grid, words, index))


class LayoutTests(unittest.TestCase):
    def check_bank(self, bank, pool):
        index = {c["answer"]: c for c in pool}
        visited = set()
        last = 1
        for layout in bank:
            grid, words = layout["grid"], layout["words"]
            self.assertEqual(words, scan(grid))
            self.assertEqual(len(words), 8)
            answers = frozenset(w["answer"] for w in words)
            self.assertNotIn(answers, visited)
            visited.add(answers)
            self.assertEqual(len(answers), 8)
            for key in ("article_id", "event_id"):
                self.assertEqual(len({index[w][key] for w in answers}), 8)
            self.assertTrue(set(CORE_TOPICS) <= {index[w]["topic"] for w in answers})
            cells = sum(9 - row.count("#") for row in grid)
            self.assertEqual(layout["crossings"], sum(map(len, answers)) - cells)
            self.assertTrue(7 <= layout["crossings"] <= 16)
            self.assertTrue(2 <= layout["cross_topic"] <= layout["crossings"])
            self.assertTrue(0 <= layout["quality"] <= last)
            last = layout["quality"]
            artifact = wire(grid, words, index)
            validate(artifact)
            self.assertEqual(check(artifact), [])

    def test_reproducible_even_with_reordered_input(self):
        pool = synthetic(60)
        original = json.dumps(pool)
        first = generate(pool, seed=81, limit=20)
        self.assertEqual(first, generate(pool[::-1], seed=81, limit=20))
        self.assertNotEqual(first, generate(pool, seed=82, limit=20))
        self.assertEqual(json.dumps(pool), original)
        self.assertEqual(list(first), json.loads(json.dumps(first, allow_nan=False)))

    def test_multiple_layouts_from_grouped_stories(self):
        pool = synthetic(150)
        for i, candidate in enumerate(pool):
            candidate["article_id"] = i // 3
            candidate["event_id"] = f"event-{i // 4}"
            if i % 5 == 0:
                candidate["topic"] = "other"
        bank, stats = generate(pool, seed=5)
        self.assertEqual(len(bank), 256)
        self.assertEqual(stats["layouts"], len(bank))
        self.assertTrue(8 <= stats["first_solution"] <= stats["nodes"] < stats["max_nodes"])
        self.assertGreater(max(layout["crossings"] for layout in bank), 7)
        used = {w["answer"] for layout in bank for w in layout["words"]}
        self.assertGreater(len(used), 32)
        self.check_bank(bank, pool)
        topics = {c["answer"]: c["topic"] for c in pool}
        counts = Counter(topics[w["answer"]] for w in bank[0]["words"])
        self.assertTrue(all(counts[t] >= 2 for t in CORE_TOPICS))

    def test_insufficient_pools_preflight_without_searching(self):
        disconnected = candidates(c * 3 for c in "ABCDEFGH")
        self.assertEqual(generate(disconnected)[1]["rejected"], {"component": 8})
        for field, reason in (("article_id", "article"), ("event_id", "event"), ("topic", "topic")):
            pool = candidates(CHAIN_WORDS)
            for item in pool:
                item[field] = pool[0][field]
            bank, stats = generate(pool)
            self.assertEqual(bank, [])
            self.assertEqual(stats["nodes"], 0)
            self.assertEqual(stats["rejected"], {reason: 1})
            self.assertFalse(stats["fallback"])
        self.assertEqual(generate([])[0], [])

    def test_small_pool_and_node_cap(self):
        pool = candidates(CHAIN_WORDS)
        bank, _ = generate(pool)
        self.assertEqual(len(bank), 1)
        self.check_bank(bank, pool)
        bank, stats = generate(pool, max_nodes=7)
        self.assertEqual(bank, [])
        self.assertIsNone(stats["first_solution"])
        self.assertEqual(stats["nodes"], 7)
        self.assertTrue(stats["budget_exhausted"])
        # Only one shared letter per answer. A connected third word is impossible.
        impossible = candidates(c * 8 + "A" for c in "BCDEFGHI")
        bank, stats = generate(impossible, max_nodes=100)
        self.assertEqual(bank, [])
        self.assertLessEqual(stats["nodes"], 100)
        self.assertTrue(stats["fallback"])

    def test_sixteen_crossings_in_a_fully_spanning_lattice(self):
        pool = candidates(f"{c}AAAAAAAA" for c in "BCDEFGHI")
        bank, _ = generate(pool)
        self.check_bank(bank, pool)
        self.assertEqual(bank[0]["crossings"], 16)
        self.assertEqual(bank[0]["leaves"], 0)

    def test_template_rescue(self):
        sample = Path(__file__).resolve().parents[1] / "init" / "sample_puzzle.json"
        original = json.loads(sample.read_text(encoding="utf-8"))
        pool = candidates(w["answer"] for w in original["words"])
        # The unconstrained search has 128 nodes, the reserve has 32.
        bank, stats = generate(pool, seed=0, max_nodes=160)
        self.assertEqual(stats["fallback_method"], "starter")
        self.assertTrue(8 <= stats["fallback_nodes"] <= 32)
        self.assertEqual(bank[0]["grid"], original["grid"])
        self.check_bank(bank, pool)

    def test_variable_length_frame_search(self):
        pool = candidates(CHAIN_WORDS)
        entries = _prepare(pool, random.Random(2))
        search = _Search(entries, [list(range(8))], 1, 500)
        search.fallback()
        self.assertEqual(search.fallback_method, "chain")
        self.assertEqual(len(search.results), 1)
        self.check_bank(list(search.results.values()), pool)
        self.assertFalse(search.path)
        self.assertFalse(any(search.counts.values()))

    def test_enforce_input_contract(self):
        pool = candidates(CHAIN_WORDS)
        for kwargs in ({"max_nodes": 0}, {"seed": True}, {"limit": -1}, {"limit": 1.5}):
            with self.subTest(options=kwargs), self.assertRaises(ValueError):
                generate(pool, **kwargs)
        for field, bad in (
            ("answer", "team"),
            ("answer", "AB"),
            ("answer", "123"),
            ("answer", "TIME"),
            ("topic", "film"),
            ("quality", True),
            ("quality", float("nan")),
            ("article_id", None),
            ("event_id", "  "),
            ("variants", []),
            ("variants", [{"cue": "direct"}]),
            ("variants", [{"clue": "T ea m", "cue": "direct", "quality": 0.9}]),
        ):
            with self.subTest(field=field, value=bad), self.assertRaises(ValueError):
                generate([{**pool[0], field: bad}, *pool[1:]])
