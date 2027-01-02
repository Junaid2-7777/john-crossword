"""Exact search paths on invented editions, with no reader executions or journal writes."""

import json
import unittest
from copy import deepcopy
from unittest.mock import patch

from creator import policy, validation
from engine.edition import Edition
from engine.placement import explain
from news.edition import digest
from tests.fixtures.puzzles import candidates, synthetic
from tests.test_engine_edition import _fixture
from tests.test_sparse import _example


def _inputs(items):
    date = "2000-02-29"
    articles = [
        {
            "id": item["article_id"],
            "topic": item["topic"],
            "published_date": date,
            "url": f"https://example.invalid/{i}",
            "title": item["answer"],
            "body": item["answer"] + ".",
        }
        for i, item in enumerate(items)
    ]
    pack = {"date": date, "articles": articles}
    pack["digest"] = digest(pack)
    bank = {"edition_digest": pack["digest"], "candidates": items}
    bank["digest"] = digest(bank)
    return pack, bank


class PlacementTests(unittest.TestCase):
    def trace(self, edition):
        saved = edition.select(policy.initial_state(), seed=2, sample_size=1)
        choice = json.loads(json.dumps(saved))
        manifest = edition.manifest
        with patch.object(edition, "play", side_effect=AssertionError):
            result = explain(edition, choice)
        self.assertEqual(json.loads(json.dumps(result)), result)
        self.assertEqual(choice, saved)
        self.assertEqual(manifest, edition.manifest)
        self.assertEqual(result["layout_id"], digest(choice["grid"]))
        self.assertEqual(result["manifest_digest"], manifest["digest"])
        steps = result["steps"]
        self.assertCountEqual([m["word"] for m in steps], [w["id"] for w in choice["words"]])
        visits = [m["node"] for m in steps]
        self.assertEqual(visits, sorted(set(visits)))
        self.assertGreaterEqual(visits[0], 1)
        self.assertEqual(visits[-1], result["selected_at"])
        self.assertLessEqual(result["first_solution"], visits[-1])
        self.assertLessEqual(visits[-1], result["nodes"])
        return result

    def test_growth_preserves_the_backtracked_gap_and_word_order(self):
        result = self.trace(Edition(*_fixture()))
        self.assertEqual(result["method"], "growth")
        self.assertEqual(
            [(s["word"], s["node"]) for s in result["steps"]],
            list(zip("7A 4D 3D 5A 6D 8A 2D 1A".split(), [1, 2, 3, 4, 5, 6, 8, 9], strict=True)),
        )

    def test_sampled_grid_is_neither_the_first_nor_last_grid(self):
        edition = Edition(*_inputs(synthetic(40)), layout_limit=8, max_nodes=2000).for_search(3)
        result = self.trace(edition)
        self.assertEqual(result["layouts"], 8)
        self.assertEqual(result["seed"], 3)
        self.assertFalse(result["reused"])
        self.assertEqual((result["first_solution"], result["selected_at"], result["nodes"]), (8, 25, 67))

    def test_both_frame_methods_count_the_earlier_growth_attempts(self):
        chain = self.trace(Edition(*_fixture(), layout_seed=3, max_nodes=40))
        self.assertEqual(chain["method"], "chain")
        self.assertEqual([s["node"] for s in chain["steps"]], list(range(33, 41)))
        answers = "TRAILER WICKET ALBUM BUDGET MEDAL MERGER ACTOR SINGER".split()
        starter = self.trace(Edition(*_inputs(candidates(answers)), max_nodes=160))
        self.assertEqual(starter["method"], "starter")
        self.assertEqual([s["node"] for s in starter["steps"]], [129, 131, 132, 133, 134, 135, 136, 137])

    def test_two_topics_and_mandatory_group_caps_on_the_second_pass(self):
        sparse = self.trace(Edition(*_example()))
        self.assertTrue(sparse["second_pass"])
        items = synthetic(40, seed=9)
        for i, item in enumerate(items):
            item.update(person=i < 30, quality=0.98 if i < 30 else 0.72)
        edition = Edition(*_inputs(items), layout_limit=12, max_nodes=2000)
        second = edition.manifest["fallback"]["search"]
        self.assertGreater(second["rejected"]["group_full"], 0)
        result = self.trace(edition)
        self.assertTrue(result["second_pass"])
        self.assertEqual(result["nodes"], second["nodes"])
        self.assertEqual(result["layouts"], second["layouts"])

    def test_editorial_rescue_can_keep_the_first_geometry(self):
        edition = Edition(*_example(validation.CORE_TOPICS, gaps=3), max_nodes=500, layout_limit=1)
        self.assertTrue(edition.manifest["fallback"]["search"])
        self.assertFalse(self.trace(edition)["second_pass"])

    def test_failed_refresh_uses_the_original_seed_and_active_manifest(self):
        base = Edition(*_fixture(), max_nodes=9)
        refreshed = base.for_search(1)
        expected = self.trace(base)
        actual = self.trace(refreshed)
        self.assertEqual(refreshed.manifest["layout_seed"], 1)
        self.assertEqual(
            actual, {**expected, "reused": True, "manifest_digest": refreshed.manifest["digest"]}
        )

    def test_rejects_tampering_and_selection_from_another_seed(self):
        edition = Edition(*_fixture())
        choice = edition.select(policy.initial_state())
        for field in ("manifest_digest", "layout_id", "pool_digest"):
            with self.subTest(field=field), self.assertRaises(ValueError):
                explain(edition, {**choice, field: "0" * 64})
        altered = deepcopy(choice)
        altered["words"][0]["id"] = "9D"
        with self.assertRaises(ValueError):
            explain(edition, altered)
        with self.assertRaises(ValueError):
            explain(edition.for_search(2), choice)

    def test_revalidates_saved_diagnostics_and_reused_seed_even_with_new_digest(self):
        def reseal(edition):
            data = edition._manifest
            del data["digest"]
            data["digest"] = digest(data)
            return edition.select(policy.initial_state())

        base = Edition(*_fixture(), max_nodes=9)
        duplicate = base.for_search(1)
        duplicate._manifest["reuse"]["source_seed"] = 2
        with self.assertRaisesRegex(ValueError, "source"):
            explain(duplicate, reseal(duplicate))
        base._manifest["layout"]["rejected"]["contact"] += 1
        with self.assertRaisesRegex(ValueError, "diagnostics"):
            explain(base, reseal(base))
