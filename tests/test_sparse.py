"""Sparse editions use the same sources, structural checks and three readers."""

import json
import unittest
from unittest.mock import patch

from creator import layout, policy, validation
from engine.edition import Edition, _construct
from news.edition import digest
from tests.test_engine_edition import _fixture
from tests.test_policy import _pool

PAIR = ("sports", "current_affairs")


def _example(topics=PAIR, gaps=0, details=0):
    pack, bank = _fixture()
    for i, item in enumerate(bank["candidates"]):
        topic = topics[i % len(topics)]
        pack["articles"][i]["topic"] = item["topic"] = topic
        if i < gaps:
            variant = item["variants"][0]
            variant["clue"] = "___ " + variant["clue"]
            variant["rule"] = "detail_gap" if i < details else "headline_gap"
    del pack["digest"], bank["digest"]
    pack["digest"] = bank["edition_digest"] = digest(pack)
    bank["digest"] = digest(bank)
    return pack, bank


class SparseEditionTests(unittest.TestCase):
    def test_regular_edition_keeps_original_digests_and_choice(self):
        with patch.object(layout, "generate", wraps=layout.generate) as generate:
            edition = Edition(*_fixture())
        generate.assert_called_once()
        self.assertNotIn("fallback", edition.manifest)
        self.assertEqual(
            edition.manifest["digest"],
            "46e65ab6ccb4ee469cdb72a75c3075cb3c64b981b08f4c70b8ac212547a712c2",
        )
        self.assertEqual(
            edition.pool.digest, "93e1d4cb772ad74ee650f47188851573afdf4070022d79231b61da4986012ddf"
        )
        self.assertEqual(
            edition.select(policy.initial_state())["id"],
            "e419dc9dda9914170b735d99fa1a3c406808e8f5def80e278edb1fb95d028dee",
        )

    def test_two_topics_keep_all_three_readers_and_strict_defaults(self):
        pack, bank = _example()
        candidates = bank["candidates"]
        self.assertFalse(layout.generate(candidates)[0])
        grids, _ = layout.generate(candidates, min_topics=2)
        with self.assertRaises(policy.NoEligibleLayouts):
            policy.Pool(grids, candidates)
        for budget in ("full", "10", "100"):
            edition = Edition(pack, bank, budget=budget)
            fallback = edition.manifest["fallback"]
            self.assertEqual(fallback["reason"], "missing_candidate_topic")
            self.assertEqual(fallback["candidate_topics"], list(PAIR))
            self.assertEqual(fallback["tier"], {"missing_topics": 1, "gap_limit": 2, "detail_gaps": 0})
            choice = edition.select(policy.initial_state())
            self.assertEqual(set(choice["forecast"]), set(validation.LIMITS))
            cells = choice["forecast"]["entertainment_fan"]["cells"]
            self.assertTrue(all(v.startswith("headline_") for v in cells.values()))
            self.assertEqual({w["topic"] for w in choice["words"]}, set(PAIR))
            self.assertEqual(len({w["article_id"] for w in choice["words"]}), 8)
        result = edition.play(choice, puzzle_id="synthetic", isolated=False)
        self.assertEqual(len(result["puzzle"]["plays"]), 3)
        self.assertEqual(result["audits"]["entertainment_fan"]["evidence_counts"]["full_articles"], 0)

    def test_every_gap_tier_preserves_all_supported_topics_and_the_budget(self):
        for count in range(3, 9):
            with self.subTest(gaps=count):
                pack, bank = _example(validation.CORE_TOPICS, gaps=count)
                edition = Edition(pack, bank, layout_limit=1, max_nodes=500)
                m = edition.manifest
                rescue = m["fallback"]
                self.assertEqual(rescue["reason"], "clue_checks")
                self.assertEqual(
                    rescue["tier"], {"missing_topics": 0, "gap_limit": count, "detail_gaps": 0}
                )
                self.assertLessEqual(rescue["total_nodes"], m["max_nodes"])
                self.assertLessEqual(rescue["proposals"], 3 * m["layout_limit"])
                self.assertEqual(m["pool"]["layout_count"], 1)
                words = edition.select(policy.initial_state())["words"]
                self.assertEqual(sum("___" in w["clue"] for w in words), count)
                self.assertEqual({w["topic"] for w in words}, set(validation.CORE_TOPICS))

    def test_least_gap_cap_then_fewest_details_before_forecasts(self):
        pack, bank = _example(gaps=6, details=5)
        for item in bank["candidates"][:5]:
            detail = item["variants"][0]
            item["variants"].append(
                {**detail, "cue": "indirect", "rule": "headline_gap", "quality": 0.3}
            )
        bank["candidates"][5]["variants"].append(
            {"clue": "Turning circle", "cue": "indirect", "rule": "fact", "quality": 0.5}
        )
        edition = Edition(pack, bank)
        self.assertEqual(edition.manifest["fallback"]["tier"]["gap_limit"], 5)
        self.assertEqual(edition.manifest["fallback"]["tier"]["detail_gaps"], 0)
        self.assertEqual(edition.pool.stats["combination_count"], 1)
        for word in edition.select(policy.initial_state())["words"]:
            if word["article_id"] < 6:
                self.assertEqual(word["variant_index"], 1)
        required = Edition(*_example(gaps=5, details=2))
        self.assertEqual(required.manifest["fallback"]["tier"]["detail_gaps"], 2)

    def test_topic_coverage_precedes_gap_count_and_quality_breaks_truncation_ties(self):
        grids, candidates = _pool(4)
        for i, item in enumerate(candidates):
            if i < 8:
                item["topic"] = PAIR[i % 2]
            elif i % 8 < 4:
                for v in item["variants"]:
                    v.update(clue="___ " + v["clue"], rule="headline_gap")
        grids[0]["quality"] = 1.0
        grids[2]["quality"] = 0.9
        for order in (grids, grids[::-1]):
            pool = policy.Pool(order, candidates, rescue_limit=1)
            self.assertEqual(pool.rescue_tier["missing_topics"], 0)
            self.assertEqual(pool.rescue_tier["gap_limit"], 4)
            self.assertEqual(pool.select(policy.initial_state())["grid"], grids[2]["grid"])

    def test_retry_can_recover_a_strict_board_beyond_the_first_layout_limit(self):
        grids, candidates = _pool(2)
        for item in candidates[:3]:
            for variant in item["variants"]:
                variant.update(clue="___ " + variant["clue"], rule="headline_gap")
        proposals = [([grids[0]], {"nodes": 25}), (grids, {"nodes": 80})]
        with patch.object(layout, "generate", side_effect=proposals) as generate:
            pool, _, fallback = _construct(candidates, seed=7, limit=1, max_nodes=120)
        self.assertEqual(generate.call_count, 2)
        self.assertEqual(generate.call_args.kwargs["max_nodes"], 95)
        self.assertEqual(fallback["total_nodes"], 105)
        self.assertEqual(fallback["tier"]["gap_limit"], 2)
        self.assertEqual(pool.select(policy.initial_state())["grid"], grids[1]["grid"])
        with patch.object(layout, "generate", return_value=proposals[0]) as generate:
            pool, _, fallback = _construct(candidates, seed=7, limit=1, max_nodes=25)
        generate.assert_called_once()
        self.assertIsNone(fallback["search"])
        self.assertEqual(pool.rescue_tier["gap_limit"], 3)

    def test_disconnected_third_topic_cannot_prevent_connected_pair(self):
        pack, bank = _example()
        pack["articles"].append(
            {**pack["articles"][0], "id": 8, "topic": "entertainment", "title": "ZZZ", "body": "ZZZ"}
        )
        bank["candidates"].append(
            {
                **bank["candidates"][0],
                "article_id": 8,
                "event_id": "event-8",
                "topic": "entertainment",
                "answer": "ZZZ",
                "span": {"title": [0, 3], "body": [0, 3]},
            }
        )
        edition = Edition(pack, bank)
        self.assertEqual(edition.manifest["fallback"]["reason"], "layout_search")
        self.assertEqual(edition.manifest["fallback"]["candidate_topics"], list(validation.CORE_TOPICS))
        words = edition.select(policy.initial_state())["words"]
        self.assertEqual({w["topic"] for w in words}, set(PAIR))

    def test_hard_constraints_and_input_errors_never_become_relaxations(self):
        for topics in (("sports",), ("sports", "other")):
            with self.assertRaisesRegex(ValueError, "No valid layout"):
                Edition(*_example(topics, gaps=8))
        for problem in ("event", "leak", "names", "people"):
            pack, bank = _example()
            items = bank["candidates"]
            if problem == "event":
                items[0]["event_id"] = items[1]["event_id"]
            elif problem == "leak":
                items[0]["variants"][0]["clue"] = "Mentioned " + items[1]["answer"]
            elif problem == "names":
                for item in items[:3]:
                    item["variants"][0]["clue"] = "First name of a reporter"
            else:
                for item in items[:5]:
                    item["variants"][0]["rule"] = "role_name"
            with self.subTest(problem=problem), self.assertRaisesRegex(ValueError, "No valid layout"):
                Edition(pack, bank)
        pack, bank = _example(validation.CORE_TOPICS)
        bank["candidates"][0]["variants"] *= 3
        with self.assertRaisesRegex(ValueError, "one or two variants"):
            Edition(pack, bank)
        with self.assertRaisesRegex(ValueError, "No valid layout"):
            Edition(*_example(), max_nodes=7)
        for bad in (1, True, 2.0, 4):
            with self.assertRaisesRegex(ValueError, "core topics"):
                layout.generate([], min_topics=bad)

    def test_positional_name_requests_share_the_two_name_limit_in_both_pools(self):
        pack, bank = _example(validation.CORE_TOPICS)
        items = bank["candidates"]
        items[0]["variants"][0]["clue"] = "First name of the governor"
        items[1]["variants"][0]["clue"] = "Last name of the reporter"
        grids, _ = layout.generate(items)
        for prompt in (
            "After Nara in the HRD minister's name",
            "Before Govardhan Reddy in the YSRCP district president's name",
            "After Mira in the name of Delta's governor",
            "Before Rao in the mayor’s name",
        ):
            items[2]["variants"][0]["clue"] = prompt
            with self.subTest(prompt=prompt):
                with self.assertRaises(policy.NoEligibleLayouts):
                    policy.Pool(grids, items)
                with self.assertRaisesRegex(ValueError, "No valid layout"):
                    Edition(pack, bank)
        items[2]["variants"][0]["clue"] = "Word after Jade in the film title"
        self.assertNotIn("fallback", Edition(pack, bank).manifest)

    def test_replays_without_mutating_inputs_or_consulting_readers(self):
        pack, bank = _example(gaps=4, details=2)
        before = json.dumps([pack, bank])
        with (
            patch("engine.edition.referee.play") as play,
            patch("engine.edition.referee.prepare") as prep,
        ):
            original = Edition(pack, bank)
            self.assertEqual(before, json.dumps([pack, bank]))
            pack["articles"].reverse()
            bank["candidates"].reverse()
            copy = Edition(pack, bank)
            self.assertEqual(original.manifest, copy.manifest)
            m = copy.manifest
            self.assertEqual(m.pop("digest"), digest(m))
            choice = original.select(policy.initial_state(), seed=17, sample_size=1)
            self.assertEqual(copy._verify_choice(json.loads(json.dumps(choice))), choice)
            play.assert_not_called()
            prep.assert_not_called()
