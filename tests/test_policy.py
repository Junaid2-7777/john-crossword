"""Independent checks for selection, trace replay, smoothing and matched controls."""

import copy
import itertools
import json
import math
import random
import string
import unittest
from functools import lru_cache

from creator import policy
from creator.validation import scan

READERS = {"sports_fan": 3, "entertainment_fan": 4, "current_affairs_fan": 6}
TOPICS = ("sports",) * 3 + ("entertainment",) * 3 + ("current_affairs",) * 2
MASK = (
    ".#####.##",
    ".#####.##",
    ".....#.##",
    ".#.#.#.#.",
    ".#.#.#.#.",
    ".#.#.....",
    ".#.#.###.",
    "##.#####.",
    "###......",
)


def _fixture(seed=0, topics=TOPICS, mask=MASK):
    """Generate only artificial strings, preserving the 7 crossings."""
    rng = random.Random(seed)
    grid = [
        "".join(rng.choice(string.ascii_uppercase) if ch == "." else ch for ch in row) for row in mask
    ]
    slots = scan(grid)
    layout = {"grid": grid, "words": slots, "quality": 0.75, "crossings": 7}
    candidates = []
    for i, (word, topic) in enumerate(zip(slots, topics, strict=True)):
        candidates.append(
            {
                "answer": word["answer"],
                "topic": topic,
                "event_id": f"{seed}-{i}",
                "article_id": seed * 8 + i,
                "quality": 0.75,
                "variants": [
                    {"clue": f"First fact {i}", "quality": 0.8, "cue": "direct"},
                    {"clue": f"Second fact {i}", "quality": 0.7, "cue": "indirect"},
                ],
            }
        )
    return layout, candidates


def _pool(n):
    layouts = []
    candidates = []
    for seed in range(n):
        layout, rows = _fixture(seed)
        layouts.append(layout)
        candidates.extend(rows)
    return layouts, candidates


def _fixed(indirect=(), either=()):
    layout, candidates = _fixture()
    for i, item in enumerate(candidates, 1):
        if i not in either:
            item["variants"] = [item["variants"][int(i in indirect)]]
    return policy.Pool([layout], candidates)


def _plays(choice, patterns):
    """Use numeric positions in fixed, hand-specified sequences of attempts."""
    result = []
    for who, (steps, gave_up) in zip(READERS, patterns, strict=True):
        attempts = []
        hits = 0
        for step in steps.split():
            word = choice["words"][int(step[0]) - 1]
            answer = word["answer"]
            if step[1] == "+":
                guess = answer
                hits += 1
            elif step[1] == "-":
                # Offset one is not a previously revealed crossing in the example.
                guess = answer[0] + ("X" if answer[1] != "X" else "Z") + answer[2:]
            else:
                guess = ""
            attempts.append({"word": word["id"], "guess": guess})
        result.append({"persona": who, "gave_up": gave_up, "attempts": attempts, "words_solved": hits})
    return result


EXAMPLE = [
    ("1+ 2+ 3+ 4+ 5- 7- 8?", True),
    ("4+ 5+ 6+ 1+ 3+ 7- 2- 8?", False),
    ("7+ 8+ 1+ 3+ 4+ 5+ 6+ 2-", False),
]
PERFECT = [("1+ 2+ 3+ 4+ 5+ 6+ 7+ 8+", False)] * 3
BLANK = [("1? 2? 3?", True), ("1? 2? 3? 4?", True), ("1? 2? 3? 4? 5? 6?", True)]


@lru_cache(None)
def _oracle(ordered, limit):
    """Sum all 256 complete binary paths, truncating the score at first stop."""
    mass = [0.0] * 9
    stopped = 0.0
    for bits in itertools.product((0, 1), repeat=8):
        weight = math.prod(p if bit else 1 - p for p, bit in zip(ordered, bits, strict=True))
        streak = solved = 0
        for bit in bits:
            if bit:
                solved += 1
                streak = 0
            else:
                streak += 1
            if streak == limit:
                stopped += weight
                break
        mass[solved] += weight
    expected_distance = sum(m * min(abs(i - 5), abs(i - 6)) for i, m in enumerate(mass))
    return mass, stopped, expected_distance


def _cost(topics, direct, rates):
    distances = []
    for who, limit in READERS.items():
        p = []
        for topic, explicit in zip(topics, direct, strict=True):
            idx = (0 if who == f"{topic}_fan" else 2) + (0 if explicit else 1)
            p.append(rates[idx])
        distances.append(_oracle(tuple(sorted(p, reverse=True)), limit)[2])
    return sum(distances) / 3 + max(distances) / 2


class ForecastTests(unittest.TestCase):
    def test_fixed_paths_and_reset(self):
        for limit in (3, 4, 6):
            for outcomes in (
                (0,) * 8,
                (1,) * 8,
                (0, 0, 1, 0, 0, 1, 0, 1),
                (1,) * (8 - limit) + (0,) * limit,
                (0,) * limit + (1,) * (8 - limit),
            ):
                dist, stop, loss = _oracle(outcomes, limit)
                prediction = policy._estimate(outcomes, limit)
                self.assertEqual(prediction.distribution, tuple(dist))
                self.assertEqual(prediction.stop_probability, stop)
                self.assertEqual(prediction.expected_distance, loss)

    def test_distribution_and_selected_mix_against_all_binary_paths(self):
        for topics in (TOPICS, (*TOPICS[:-1], "other")):
            layout, entries = _fixture(topics=topics)
            pool = policy.Pool([layout], entries)
            self.assertEqual(pool.stats["combination_count"], 256)
            if topics == TOPICS:
                self.assertEqual(pool.stats["signature_count"], 48)
            for pairs in (
                [(5, 1), (4, 2), (4, 2), (2, 4)],
                [(95, 5), (85, 15), (85, 15), (60, 40)],
                [(70, 30), (50, 50), (45, 55), (20, 80)],
                [(1, 2000), (40, 7), (17, 1), (3, 5)],
                [(7, 3)] * 4,
            ):
                pairs = [*pairs, (3, 3)]
                state = {
                    "round": 3,
                    "counts": {k: list(pair) for k, pair in zip(policy.CELLS, pairs, strict=True)},
                }
                rates = [a / (a + b) for a, b in pairs]
                choice = pool.select(state)
                brute = min(_cost(topics, bits, rates) for bits in itertools.product((0, 1), repeat=8))
                selected = [w["cue"] == "direct" for w in choice["words"]]
                self.assertAlmostEqual(brute, choice["loss"], places=12)
                self.assertAlmostEqual(_cost(topics, selected, rates), choice["loss"], places=12)
                for who, limit in READERS.items():
                    forecast = choice["forecast"][who]
                    probabilities = tuple(forecast["word_probs"][k] for k in forecast["order"])
                    self.assertEqual(probabilities, tuple(sorted(probabilities, reverse=True)))
                    dist, stop, loss = _oracle(probabilities, limit)
                    self.assertAlmostEqual(sum(forecast["distribution"]), 1.0)
                    for expected, actual in zip(dist, forecast["distribution"], strict=True):
                        self.assertAlmostEqual(expected, actual, places=12)
                    self.assertAlmostEqual(
                        forecast["expected_solved"], sum(i * p for i, p in enumerate(dist))
                    )
                    self.assertAlmostEqual(forecast["in_band_probability"], dist[5] + dist[6])
                    self.assertAlmostEqual(forecast["stop_probability"], stop)
                    self.assertAlmostEqual(forecast["expected_distance"], loss)

    def test_initial_choice_and_shared_square_ties(self):
        mask = ("...###.##", *MASK[1:-1], "########.")
        layout, candidates = _fixture(mask=mask)
        pool = policy.Pool([layout], candidates)
        result = pool.select(policy.initial_state())
        self.assertEqual([word["id"] for word in result["words"][:2]], ["1A", "1D"])
        self.assertEqual(result["forecast"]["sports_fan"]["order"][:2], ["1A", "1D"])
        self.assertEqual(
            [word["topic"] for word in result["words"] if word["cue"] == "indirect"],
            ["current_affairs"],
        )
        self.assertEqual(result["forecast"], result["frozen_forecast"])
        self.assertAlmostEqual(result["loss"], 0.8874, places=4)
        self.assertGreater(result["selection"]["runner_up"]["loss"], result["loss"])


class LearningTests(unittest.TestCase):
    def setUp(self):
        self.state = policy.initial_state()
        self.choice = _fixed(indirect=(2, 6, 8)).select(self.state)
        self.plays = _plays(self.choice, EXAMPLE)

    def test_example_counts_and_metrics(self):
        learned, audit = policy.update(self.state, self.choice, self.plays)
        self.assertEqual(
            learned,
            {
                "round": 1,
                "counts": {
                    "full_direct": [10, 1],
                    "full_indirect": [7, 2],
                    "headline_direct": [11, 5],
                    "headline_indirect": [3, 8],
                    "headline_partial": [3, 3],
                },
            },
        )
        self.assertEqual(
            audit["delta"],
            {
                "full_direct": [5, 0],
                "full_indirect": [3, 0],
                "headline_direct": [7, 3],
                "headline_indirect": [1, 4],
                "headline_partial": [0, 0],
            },
        )
        self.assertEqual(audit["rates_before"], policy.rates(self.state))
        self.assertEqual(audit["rates_after"], policy.rates(learned))
        self.assertEqual(len(audit["observations"]), 23)
        self.assertNotIn(
            self.choice["words"][5]["id"],
            [obs["word"] for obs in audit["observations"] if obs["persona"] == "sports_fan"],
        )
        self.assertIn("1 unplayed slot", audit["explanation"])
        scores = policy.metrics(self.choice, self.plays)
        expected = {
            "solved": dict(zip(READERS, [4, 5, 7], strict=True)),
            "worst_distance": 1,
            "in_band": 1,
            "attempts": 23,
            "skipped": 1,
            "blanks": 2,
            "gave_up": 1,
            "early_stops": 1,
            "unplayed": dict(zip(READERS, [1, 0, 0], strict=True)),
            "mean_distance": 2 / 3,
        }
        for key, value in expected.items():
            self.assertEqual(scores[key], value)
        self.assertEqual(scores["loss"], 2 / 3 + 0.5)
        brier = (
            5 * (1 / 6) ** 2
            + 3 * (2 / 6) ** 2
            + 7 * (2 / 6) ** 2
            + 3 * (4 / 6) ** 2
            + (4 / 6) ** 2
            + 4 * (2 / 6) ** 2
        ) / 23
        self.assertAlmostEqual(scores["brier"], brier)
        self.assertEqual(scores["frozen_brier"], scores["brier"])
        self.assertEqual(scores["order_pairs"], 21 + 28 + 28)

    def test_learning_changes_the_following_choice(self):
        learned, _ = policy.update(self.state, self.choice, self.plays)
        pool = _fixed(indirect=(8,), either=(4,))
        a = pool.select(self.state)
        b = pool.select(learned)
        self.assertAlmostEqual(a["loss"], 0.8874, places=4)
        self.assertAlmostEqual(a["selection"]["runner_up"]["loss"], 0.9203, places=4)
        self.assertAlmostEqual(b["loss"], 0.7657, places=4)
        self.assertAlmostEqual(b["selection"]["runner_up"]["loss"], 0.8146, places=4)
        self.assertAlmostEqual(b["forecast"]["sports_fan"]["stop_probability"], 0.201, places=3)
        for who, d in zip(READERS, [0.4911, 0.4998, 0.5225], strict=True):
            self.assertAlmostEqual(b["forecast"][who]["expected_distance"], d, places=4)
        self.assertEqual(a["words"][3]["cue"], "direct")
        self.assertEqual(b["words"][3]["cue"], "indirect")
        self.assertAlmostEqual(b["frozen_forecast"]["sports_fan"]["word_probs"]["4D"], 2 / 6)
        self.assertAlmostEqual(b["forecast"]["sports_fan"]["word_probs"]["4D"], 3 / 11)
        comparison = policy.compare(b, _plays(b, EXAMPLE), a, _plays(a, PERFECT))
        self.assertTrue(comparison["changed"])
        self.assertFalse(comparison["layout_changed"])
        self.assertEqual(comparison["clues_changed"], [a["words"][3]["answer"]])
        self.assertAlmostEqual(comparison["mean_distance_delta"], 2 / 3 - 2)
        paired = comparison["adaptive"]
        self.assertEqual(comparison["brier_delta"], paired["brier"] - paired["frozen_brier"])
        self.assertNotEqual(paired["frozen_brier"], comparison["control"]["brier"])
        self.assertEqual(learned["round"], 1)

    def test_extremes_no_observation_and_last_attempt_stop(self):
        direct = _fixed().select(self.state)
        for pattern, n, expected_distance in [(BLANK, 13, 5), (PERFECT, 24, 2)]:
            plays = _plays(direct, pattern)
            after, audit = policy.update(self.state, direct, plays)
            self.assertEqual(len(audit["observations"]), n)
            self.assertEqual(after["counts"]["full_indirect"], [4, 2])
            self.assertEqual(after["counts"]["headline_indirect"], [2, 4])
            self.assertEqual(policy.metrics(direct, plays)["mean_distance"], expected_distance)
        pattern = [("1? 2? 3+ 4+ 5+ 6? 7? 8?", True), *PERFECT[1:]]
        scores = policy.metrics(direct, _plays(direct, pattern))
        self.assertEqual((scores["attempts"], scores["gave_up"], scores["skipped"]), (24, 1, 0))
        self.assertEqual(scores["early_stops"], 0)
        self.assertEqual(scores["unplayed"], dict.fromkeys(READERS, 0))

    def test_replay_after_json_round_trip_and_reordered_personas(self):
        pool = policy.Pool(*_pool(6))
        state = policy.initial_state()
        history = []
        for seed, pattern in enumerate((EXAMPLE, PERFECT, BLANK, EXAMPLE, EXAMPLE)):
            choice = pool.select(state, seed=seed, sample_size=3)
            plays = _plays(choice, pattern)
            before = copy.deepcopy((state, choice, plays))
            after, audit = policy.update(state, choice, plays)
            self.assertEqual((state, choice, plays), before)
            history.append([choice, plays, after, audit])
            state = after
        replay = policy.initial_state()
        independent = copy.deepcopy(replay["counts"])
        for seed, (choice, plays, learned, audit) in enumerate(
            json.loads(json.dumps(history, sort_keys=True))
        ):
            self.assertEqual(choice, pool.select(replay, seed=seed, sample_size=3))
            replay, record = policy.update(replay, choice, list(reversed(plays)))
            self.assertEqual(record, audit)
            self.assertEqual(learned, replay)
            for play in plays:
                for attempt in play["attempts"]:
                    word = next(w for w in choice["words"] if w["id"] == attempt["word"])
                    view = (
                        "full" if play["persona"].removesuffix("_fan") == word["topic"] else "headline"
                    )
                    independent[f"{view}_{word['cue']}"][int(word["answer"] != attempt["guess"])] += 1
            self.assertEqual(replay, {"round": seed + 1, "counts": independent})
        self.assertEqual(state, replay)

    def test_reject_partial_or_tampered_rounds(self):
        for mutation in (
            lambda p: p.pop(),
            lambda p: p[1].update(persona="sports_fan"),
            lambda p: p[0].update(gave_up=False),
            lambda p: p[0].update(words_solved=3),
            lambda p: p[2]["attempts"].pop(),
            lambda p: p[0]["attempts"].append({"word": "6D", "guess": ""}),
            lambda p: p[0]["attempts"][0].update(word="8A"),
            lambda p: p[0]["attempts"][0].update(word="91D"),
            lambda p: p[0]["attempts"][0].update(guess=5),
            lambda p: p[0].update(words_solved=True),
        ):
            plays = copy.deepcopy(self.plays)
            mutation(plays)
            with self.assertRaises(ValueError):
                policy.update(self.state, self.choice, plays)
        learned, _ = policy.update(self.state, self.choice, self.plays)
        with self.assertRaisesRegex(ValueError, "stale"):
            policy.update(learned, self.choice, self.plays)
        self.choice["words"][0]["cue"] = "indirect"
        with self.assertRaisesRegex(ValueError, "changed"):
            policy.update(self.state, self.choice, self.plays)
        self.assertEqual(self.state, policy.initial_state())

    def test_reject_invalid_state(self):
        for value in ([], [-1, 2], [0, 1], [True, 1], [4.1, 2], [1, 1, 1]):
            state = policy.initial_state()
            state["counts"]["full_direct"] = value
            with self.assertRaises(ValueError):
                policy.rates(state)
        for state in (
            {},
            {**policy.initial_state(), "round": -1},
            {**policy.initial_state(), "round": True},
            {**policy.initial_state(), "counts": {}},
            {**policy.initial_state(), "articles": []},
        ):
            with self.assertRaises(ValueError):
                policy.rates(state)


class PoolTests(unittest.TestCase):
    def test_name_fragments_count_even_when_the_clue_does_not_ask_for_a_name(self):
        layout, candidates = _fixture()
        for item in candidates[:4]:
            item["person"] = True
        self.assertEqual(policy.Pool([layout], candidates).stats["combination_count"], 256)
        candidates[4]["person"] = True
        with self.assertRaises(policy.NoEligibleLayouts):
            policy.Pool([layout], candidates)

    def test_clipped_words_are_limited_before_any_play(self):
        layout, candidates = _fixture()
        for item in candidates:
            item["variants"][0]["clue"] = "___ " + item["variants"][0]["clue"]
        pool = policy.Pool([layout], candidates)
        valid = sum(math.comb(8, k) for k in range(3))
        self.assertEqual(pool.stats["combination_count"], valid)
        self.assertEqual(pool.stats["rejected_combinations"], 256 - valid)
        choice = pool.select(policy.initial_state())
        self.assertLessEqual(sum("___" in word["clue"] for word in choice["words"]), 2)
        for item in candidates[:3]:
            item["variants"] = item["variants"][:1]
        with self.assertRaisesRegex(ValueError, "no eligible"):
            policy.Pool([layout], candidates)

    def test_sampling_is_reproducible_and_blind_to_state(self):
        layouts, candidates = _pool(12)
        pool = policy.Pool(layouts, candidates)
        reversed_pool = policy.Pool(layouts[::-1], candidates[::-1])
        self.assertEqual(pool.digest, reversed_pool.digest)
        self.assertEqual(pool.stats["combination_count"], 12 * 256)
        self.assertEqual(pool.stats["answer_set_count"], 12)
        state = policy.initial_state()
        first = pool.select(state)
        learned, _ = policy.update(state, first, _plays(first, PERFECT))
        distinct = set()
        for seed in range(12):
            baseline = pool.select(state, seed=seed, sample_size=3)
            self.assertEqual(baseline, reversed_pool.select(state, seed=seed, sample_size=3))
            adaptive = pool.select(learned, seed=seed, sample_size=3)
            self.assertEqual(baseline["sample_digest"], adaptive["sample_digest"])
            self.assertEqual(adaptive["selection"]["combination_count"], 3 * 256)
            distinct.add(adaptive["sample_digest"])
        self.assertGreater(len(distinct), 6)
        self.assertEqual(first, pool.select(state, sample_size=200))
        layouts[0]["grid"][0] = "#########"
        candidates[0]["variants"][0]["clue"] = "Changed"
        altered = pool.select(state)
        altered["words"][0]["clue"] = "Edited"
        altered["grid"][0] = "#########"
        altered["forecast"]["sports_fan"]["distribution"][0] = 42
        self.assertEqual(first, pool.select(state))

    def test_leak_checks_same_clue_and_different_answer(self):
        layout, candidates = _fixture()
        own = candidates[0]["answer"].lower()
        other = candidates[1]["answer"].lower()
        candidates[0]["variants"][0]["clue"] = f"A {'-'.join(own)} thing"
        candidates[0]["variants"][1]["clue"] = f"Any pre{other}fix can survive"
        candidates[2]["variants"][1]["clue"] = f"Said '{other}' yesterday"
        pool = policy.Pool([layout], candidates)
        self.assertEqual(pool.stats["rejected_variants"], 2)
        self.assertEqual(pool.stats["combination_count"], 64)
        words = pool.select(policy.initial_state())["words"]
        self.assertEqual(words[0]["variant_index"], 1)
        self.assertEqual(words[2]["variant_index"], 0)
        candidates[0]["variants"][1]["clue"] = f"After the {other}, a new event"
        with self.assertRaisesRegex(ValueError, "no eligible"):
            policy.Pool([layout], candidates)

    def test_hard_gates_and_duplicate_layouts(self):
        layouts, candidates = _pool(4)
        candidates[0]["event_id"] = candidates[1]["event_id"]
        candidates[14]["topic"] = candidates[15]["topic"] = "other"
        candidates.pop(16)
        dedup = policy.Pool([*layouts, layouts[-1]], candidates)
        self.assertEqual(dedup.stats["layout_count"], 1)
        self.assertEqual(dedup.stats["rejected_layouts"], 4)
        self.assertEqual(dedup.select(policy.initial_state())["grid"], layouts[-1]["grid"])
        with self.assertRaisesRegex(ValueError, "conflicting quality"):
            policy.Pool([*layouts, {**layouts[-1], "quality": 0.1}], candidates)

    def test_invalid_inputs_and_sampling(self):
        layout, entries = _fixture()
        for mutation in (
            lambda e: e.append(e[0]),
            lambda e: e[0].update(topic="new"),
            lambda e: e[0].update(quality=float("nan")),
            lambda e: e[0].update(variants=[]),
            lambda e: e[0]["variants"][0].update(quality=1.1),
            lambda e: e[0]["variants"][0].update(cue="unsure"),
            lambda e: e[0]["variants"][0].update(clue=" "),
            lambda e: e[0].update(event_id=None),
        ):
            bad = copy.deepcopy(entries)
            mutation(bad)
            with self.assertRaises(ValueError):
                policy.Pool([layout], bad)
        for bad in ({"crossings": 9}, {"words": []}, {"grid": []}):
            with self.assertRaises(ValueError):
                policy.Pool([{**layout, **bad}], entries)
        pool = policy.Pool([layout], entries)
        for args in (
            {"sample_size": 0},
            {"sample_size": False},
            {"sample_size": 1.2},
            {"seed": True},
        ):
            with self.assertRaises(ValueError):
                pool.select(policy.initial_state(), **args)

    def test_control_must_share_subset_and_use_frozen_priors(self):
        pool = policy.Pool(*_pool(8))
        a = pool.select(policy.initial_state())
        plays = _plays(a, EXAMPLE)
        same = policy.compare(a, plays, a, plays[::-1])
        self.assertFalse(same["changed"])
        self.assertEqual(same["mean_distance_delta"], 0)
        self.assertEqual(same["brier_delta"], 0)
        learned, _ = policy.update(policy.initial_state(), a, plays)
        b = pool.select(learned)
        with self.assertRaisesRegex(ValueError, "frozen"):
            policy.compare(a, plays, b, _plays(b, EXAMPLE))
        with self.assertRaisesRegex(ValueError, "same pool"):
            policy.compare(
                b, _plays(b, EXAMPLE), pool.select(policy.initial_state(), sample_size=4), plays
            )
        with self.assertRaisesRegex(ValueError, "deterministic"):
            policy.compare(a, plays, a, _plays(a, PERFECT))


if __name__ == "__main__":
    unittest.main()
