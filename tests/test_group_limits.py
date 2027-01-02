"""Early rejection can save a small edition without weakening a single editorial limit."""

import unittest

from creator import layout, policy
from engine.edition import _construct
from tests.fixtures.puzzles import CHAIN_WORDS, candidates, synthetic


class EditorialPruningTests(unittest.TestCase):
    def test_only_count_slots_that_cannot_avoid_the_group(self):
        items = candidates(CHAIN_WORDS)
        first, last, flex, fixed, requested, mixed = items[:6]
        first["variants"][0]["clue"] = "First name of the conductor"
        last["variants"][0]["clue"] = "After Ren in the author's name"
        flex["variants"] += [dict(flex["variants"][0], clue="Last name of an author")]
        fixed["person"] = True
        requested["variants"][0]["rule"] = "batting"
        mixed["variants"][0]["rule"] = "contract"
        mixed["variants"].append(dict(mixed["variants"][0], clue="First name of an actor"))
        (names, name_cap), (people, people_cap) = policy.mandatory_groups(items)
        self.assertEqual((names, name_cap), (set(CHAIN_WORDS[:2]), 2))
        self.assertEqual((people, people_cap), (set(CHAIN_WORDS[:6]) - {flex["answer"]}, 4))

    def test_initial_grids_can_be_rejected_while_the_retry_finds_standard_options(self):
        # The first 30 entries are more desirable to the geometric ranking but all name people.
        items = synthetic(40, seed=9)
        for i, entry in enumerate(items):
            entry.update(person=i < 30, quality=0.98 if i < 30 else 0.72)
        pool, stats, retry = _construct(items, seed=0, limit=12, max_nodes=2000)
        self.assertIsNotNone(pool)
        self.assertEqual(retry["reason"], "clue_checks")
        self.assertEqual(retry["tier"], {"missing_topics": 0, "gap_limit": 2, "detail_gaps": 0})
        self.assertGreater(retry["search"]["rejected"]["group_full"], 0)
        self.assertEqual(stats["nodes"] + retry["search"]["nodes"], retry["total_nodes"])
        self.assertLessEqual(retry["total_nodes"], 2000)
        self.assertLessEqual(retry["proposals"], 3 * 12)
        self.assertEqual(
            pool.digest, _construct(items[::-1], seed=0, limit=12, max_nodes=2000)[0].digest
        )
        people = {c["answer"] for c in items if c["person"]}
        for seed in range(24):
            solved = pool.select(policy.initial_state(), seed=seed, sample_size=1)
            self.assertLessEqual(sum(word["answer"] in people for word in solved["words"]), 4)

    def test_both_growth_and_frame_fallback_respect_limits(self):
        items = candidates(CHAIN_WORDS)
        for maximum in (40, 320, 5000):
            for n, cap in ((5, 4), (3, 2)):
                with self.subTest(nodes=maximum, n=n):
                    caps = ((set(CHAIN_WORDS[:n]), cap),)
                    grids, report = layout.generate(items, group_caps=caps, max_nodes=maximum)
                    self.assertFalse(grids)
                    self.assertLessEqual(report["nodes"], maximum)
                    self.assertGreater(report["rejected"].get("group_limit", 0), 0)
        for invalid in (True, 0, 1.1, -1):
            with self.assertRaises(ValueError):
                layout.generate(items, group_caps=((set(), invalid),))
