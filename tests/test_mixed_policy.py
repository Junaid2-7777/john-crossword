"""Check the five-group selector against exhaustive play on an invented grid."""

import itertools
import unittest

from creator import policy
from tests.test_policy import EXAMPLE, READERS, TOPICS, _fixture, _oracle, _plays

# Each pair gives the headline support of the direct and indirect wording.
# A specialist still sees the original direct or indirect cue in both cases.
HINTS = ("PP", "SL", "SL", "PP", "SL", "SL", "PL", "SP")
HEADLINE = {"S": "headline_direct", "L": "headline_indirect", "P": "headline_partial"}
FULL = ("full_direct", "full_indirect")
GROUPS = (*FULL, *HEADLINE.values())
PRIORS = dict(zip(GROUPS, ([5, 1], [4, 2], [4, 2], [2, 4], [3, 3]), strict=True))


def _board(fixed=None):
    layout, entries = _fixture()
    for i, entry in enumerate(entries):
        for j, variant in enumerate(entry["variants"]):
            variant["partial"] = HINTS[i][j] == "P"
            variant["quality"] = 0.5
        if fixed is not None:
            entry["variants"] = [entry["variants"][fixed[i]]]
    return tuple(w["id"] for w in layout["words"]), policy.Pool([layout], entries)


def _groups(who, options):
    return tuple(
        FULL[j] if who == TOPICS[i] + "_fan" else HEADLINE[HINTS[i][j]] for i, j in enumerate(options)
    )


def _predict(who, options, counts):
    groups = _groups(who, options)
    probabilities = tuple(counts[g][0] / sum(counts[g]) for g in groups)
    order = sorted(range(8), key=probabilities.__getitem__, reverse=True)
    # The test oracle sums all 256 hit/miss paths and stops at the first terminal streak.
    mass, stop, distance = _oracle(tuple(probabilities[i] for i in order), READERS[who])
    return groups, probabilities, order, mass, stop, distance


def _winner(counts):
    losses = {}
    profiles = set()
    for options in itertools.product((0, 1), repeat=8):
        predictions = [_predict(who, options, counts) for who in READERS]
        profiles.add(tuple(tuple(p[0].count(g) for g in GROUPS) for p in predictions))
        costs = [p[-1] for p in predictions]
        losses[options] = sum(costs) / 3 + max(costs) / 2

    def preference(options):
        # Only 1D, 2D, 4D and 8A cross once. The two opening words are First and
        # Second. Every other editorial preference is constant on this grid.
        return sum(options[i] for i in (0, 1, 3, 7)), -len(set(options)), options

    minimum = min(losses.values())
    tied = [options for options, loss in losses.items() if loss <= minimum + 1e-12]
    return min(tied, key=preference), minimum, len(profiles)


class MixedPolicyTests(unittest.TestCase):
    def check_forecast(self, slots, options, counts, forecasts):
        for who in READERS:
            groups, probabilities, order, mass, stop, distance = _predict(who, options, counts)
            actual = forecasts[who]
            self.assertEqual(actual["cells"], dict(zip(slots, groups, strict=True)))
            self.assertEqual(actual["word_probs"], dict(zip(slots, probabilities, strict=True)))
            self.assertEqual(actual["order"], [slots[i] for i in order])
            for observed, expected in zip(actual["distribution"], mass, strict=True):
                self.assertAlmostEqual(observed, expected, places=12)
            self.assertAlmostEqual(actual["stop_probability"], stop, places=12)
            self.assertAlmostEqual(actual["expected_distance"], distance, places=12)
            self.assertAlmostEqual(actual["in_band_probability"], sum(mass[5:7]), places=12)
            mean = sum(k * p for k, p in enumerate(mass))
            self.assertAlmostEqual(actual["expected_solved"], mean, places=12)

    def test_every_reader_encounters_all_five_groups(self):
        options = (0, 0, 1, 1, 0, 1, 0, 1)
        slots, pool = _board(options)
        state = {"round": 0, "counts": PRIORS}
        choice = pool.select(state)
        for who in READERS:
            self.assertEqual(set(_groups(who, options)), set(GROUPS))
        self.check_forecast(slots, options, PRIORS, choice["forecast"])

        # The sports reader stops after seven attempts. Count only reached slots.
        plays = _plays(choice, EXAMPLE)
        expected = {g: [0, 0] for g in GROUPS}
        for play in plays:
            groups = _groups(play["persona"], options)
            for attempt in play["attempts"]:
                i = slots.index(attempt["word"])
                miss = attempt["guess"] != choice["words"][i]["answer"]
                expected[groups[i]][int(miss)] += 1
        _, update = policy.update(state, choice, plays)
        self.assertEqual(update["delta"], expected)
        self.assertEqual(sum(map(sum, expected.values())), 23)

    def test_mixed_winner_matches_every_variant_combination(self):
        slots, pool = _board()
        self.assertEqual(pool.stats["combination_count"], 256)
        winners = set()
        for partial in ([3, 17], [17, 3]):
            with self.subTest(partial=partial):
                pairs = ([8, 7], [4, 5], [7, 6], [4, 6], partial)
                counts = dict(zip(GROUPS, pairs, strict=True))
                winner, loss, profiles = _winner(counts)
                self.assertLess(profiles, 256)
                self.assertEqual(pool.stats["signature_count"], profiles)
                choice = pool.select({"round": 2, "counts": counts})
                self.assertEqual(tuple(w["variant_index"] for w in choice["words"]), winner)
                self.assertAlmostEqual(choice["loss"], loss, places=12)
                self.check_forecast(slots, winner, counts, choice["forecast"])
                self.check_forecast(slots, winner, PRIORS, choice["frozen_forecast"])
                winners.add(winner)
        self.assertEqual(len(winners), 2)
