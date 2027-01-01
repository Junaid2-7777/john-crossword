"""The fifth estimate has its own outcomes and cannot change the layouts or the player."""

import copy
import unittest

from creator import bank, policy
from engine import suite
from tests.test_policy import EXAMPLE, _fixture, _plays
from tools import learning_study as research


class SignalTests(unittest.TestCase):
    def test_title_support_boundaries(self):
        words = ["orchid", "coast", "festival", "valley", "brass", "maiden"]
        for count, size, expected in [
            (0, 4, False),
            (1, 6, False),
            (1, 5, True),
            (2, 5, True),
            (2, 4, False),
        ]:
            with self.subTest(anchors=count, size=size):
                v = {"anchors": words[:count], "rule": "event", "clue": " ".join(words[:size])}
                self.assertIs(bank.partial_hint(v), expected)
                self.assertFalse(bank.partial_hint({**v, "rule": "headline_gap"}))

    def test_hint_is_persona_dependent_and_selection_is_sealed(self):
        layout, entries = _fixture()
        for item in entries:
            for variant in item["variants"]:
                variant["partial"] = True
        pool = policy.Pool([layout], entries)
        choice = pool.select(policy.initial_state())
        for who, f in choice["forecast"].items():
            for w in choice["words"]:
                cell = "full_" + w["cue"] if who == w["topic"] + "_fan" else "headline_partial"
                self.assertEqual(f["cells"][w["id"]], cell)
                if cell == "headline_partial":
                    self.assertEqual(f["word_probs"][w["id"]], 0.5)
        loss = [f["expected_distance"] for f in choice["forecast"].values()]
        self.assertAlmostEqual(choice["loss"], sum(loss) / len(loss) + max(loss) / 2)
        plays = _plays(choice, EXAMPLE)
        state, update = policy.update(policy.initial_state(), choice, plays)
        observed = [x for x in update["observations"] if x["cell"] == "headline_partial"]
        self.assertEqual(sum(state["counts"]["headline_partial"]), 6 + len(observed))
        self.assertEqual(update["delta"]["headline_direct"], [0, 0])
        choice["words"][0].pop("partial")
        with self.assertRaisesRegex(ValueError, "changed"):
            policy.update(policy.initial_state(), choice, plays)

    def test_comparison_modifies_only_support_tags(self):
        clue = {"rule": "event", "anchors": ["prize"], "clue": "Dublin stage prize"}
        data = {"candidates": [{"variants": [clue]}], "digest": "test"}
        revised = research.prepare_model(data, True)
        original = research.prepare_model(data, False)
        self.assertNotIn("partial", clue)
        self.assertTrue(revised["candidates"][0]["variants"][0]["partial"])
        self.assertEqual(original["candidates"], data["candidates"])
        self.assertEqual(research.prepare_model(revised, False), original)
        self.assertTrue(set(research.BLOCKS["design"]).isdisjoint(research.BLOCKS["confirmation"]))
        self.assertEqual([suite._day(day).day for day in research.BLOCKS["design"]], list(range(16, 21)))

    def test_each_predeclared_guard_matters(self):
        evidence = {
            "geometry_and_draws": "same",
            "construction": {"pools": 50},
            "adaptive": {
                "mean_distance": 0.5,
                "brier": 0.13,
                "all_in_band": 220,
                "early_stops": 70,
                "plays": 3000,
            },
        }
        a = {k: copy.deepcopy(evidence) for k in research.SCHEDULES}
        b = copy.deepcopy(a)
        b["sampled"]["adaptive"].update(mean_distance=0.4, brier=0.12, all_in_band=200, early_stops=100)
        self.assertEqual(research.decide(a, b)["preferred"], "five")
        for field, value in (
            ("mean_distance", 0.5),
            ("brier", 0.13),
            ("all_in_band", 199),
            ("early_stops", 101),
        ):
            alt = copy.deepcopy(b)
            alt["sampled"]["adaptive"][field] = value
            self.assertEqual(research.decide(a, alt)["preferred"], "four")
        b["complete"]["adaptive"]["mean_distance"] = 0.51
        self.assertEqual(research.decide(a, b)["preferred"], "four")
        b["complete"]["geometry_and_draws"] = "changed"
        with self.assertRaises(ValueError):
            research.decide(a, b)


if __name__ == "__main__":
    unittest.main()
