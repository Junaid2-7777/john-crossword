"""Storage-independent checks across construction, selection, reading and export."""

import json
import unittest
from copy import deepcopy
from unittest.mock import patch

from creator import policy, validation
from engine.edition import Edition
from init.check_puzzle import check
from news.edition import digest
from solver import referee
from tests.fixtures.puzzles import fixture


def _fixture(distractors=0):
    puzzle, articles = fixture()
    candidates = []
    for i, (word, story) in enumerate(zip(puzzle["words"], articles, strict=True)):
        story.update(id=i, topic=validation.TOPICS[i % 4], body=story["title"] + ".")
        candidates.append(
            {
                "answer": word["answer"],
                "event_id": f"event-{i}",
                "article_id": i,
                "topic": story["topic"],
                "quality": 0.8,
                "variants": [{"cue": "direct", "clue": word["clue"], "quality": 0.8}],
                "span": {"title": [0, 4], "body": [0, 4]},
            }
        )
    for topic in validation.TOPICS:
        for n in range(distractors):
            key = f"{topic}-{n}"
            articles.append(
                {
                    "id": key,
                    "topic": topic,
                    "published_date": puzzle["news_date"],
                    "url": f"https://example.invalid/{key}",
                    "title": f"New report {n}",
                    "body": f"Another dispatch {n}.",
                }
            )
    pack = {"date": puzzle["news_date"], "articles": articles}
    pack["digest"] = digest(pack)
    bank = {"edition_digest": pack["digest"], "candidates": candidates}
    bank["digest"] = digest(bank)
    return pack, bank


class Inputs(unittest.TestCase):
    def test_rejects_cross_date_or_misaligned_stories(self):
        for field, value in (("published_date", "wrong"), ("topic", "other"), ("id", 1)):
            pack, bank = _fixture()
            pack["articles"][0][field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                Edition(pack, bank)
        pack, bank = _fixture()
        with self.assertRaisesRegex(ValueError, "different edition"):
            Edition(pack, {**bank, "edition_digest": "unrelated"})
        with self.assertRaisesRegex(ValueError, "Budget"):
            Edition(pack, bank, budget="empty")
        with self.assertRaisesRegex(ValueError, "No valid layout"):
            Edition(pack, {**bank, "candidates": bank["candidates"][:7]})

    def test_whole_word_required_in_both_sources(self):
        for field in ("title", "body"):
            pack, bank = _fixture()
            del bank["candidates"][0]["span"]
            pack["articles"][0][field] = "Teamwork is valuable."
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, field):
                Edition(pack, bank)
            pack["articles"][0][field] = "The team’s performance"
            Edition(pack, bank)

    def test_explicit_source_offsets_are_checked(self):
        pack, bank = _fixture()
        bank["candidates"][0]["span"]["title"] = [2, 6]
        with self.assertRaisesRegex(ValueError, "title"):
            Edition(pack, bank)

    def test_caps_are_nested_and_reproducible(self):
        pack, bank = _fixture(distractors=104)
        full = Edition(pack, bank)
        small = Edition(pack, bank, budget="10")
        large = Edition(pack, bank, budget="100")
        self.assertEqual(len(full.articles), 424)
        self.assertEqual(len(small.articles), 40)
        self.assertEqual(len(large.articles), 400)
        self.assertLess(set(small.manifest["article_ids"]), set(large.manifest["article_ids"]))
        self.assertLess(set(large.manifest["article_ids"]), set(full.manifest["article_ids"]))
        self.assertEqual(small.manifest["counts"], dict.fromkeys(validation.TOPICS, 10))
        self.assertEqual(small.manifest["answers"], full.manifest["answers"])
        for edition in (full, small, large):
            manifest = edition.manifest
            expected = manifest.pop("digest")
            self.assertEqual(digest(manifest), expected)
            self.assertEqual(edition.pool.digest, manifest["pool_digest"])
        pack["articles"].reverse()
        bank["candidates"].reverse()
        self.assertEqual(full.manifest, Edition(pack, bank).manifest)
        self.assertEqual(small.manifest, Edition(pack, bank, budget="10").manifest)
        result = small.play(small.select(policy.initial_state()), puzzle_id="probe", isolated=False)
        for trace in result["audits"].values():
            self.assertEqual(trace["evidence_counts"], {"headlines": 40, "full_articles": 10})

    def test_runner_up_benefits_a_story_and_cap_filters_its_candidates(self):
        pack, bank = _fixture(distractors=10)
        extras = ("RUNE", "LION", "MILK", "NAVY", "QUAY", "FISH", "CAKE", "LAMP", "TOWN")
        for n, answer in enumerate(extras):
            story = pack["articles"][8 + n]
            title = answer if n else "RUNE MATCH"
            story.update(title=title, body=title)
            for item in title.split():
                bank["candidates"].append(
                    {
                        "answer": item,
                        "event_id": story["id"],
                        "article_id": story["id"],
                        "topic": "sports",
                        "quality": 0.5 if n else 0.45,
                        "variants": [{"cue": "direct", "clue": "Local occasion", "quality": 0.7}],
                    }
                )
        capped = Edition(pack, bank, budget="10", layout_limit=4)
        self.assertIn("sports-0", capped.manifest["article_ids"])
        self.assertIn("MATCH", capped.manifest["answers"])
        self.assertEqual(len(capped.candidates), len(bank["candidates"]) - 1)
        for candidate in capped.candidates:
            self.assertIn(candidate["article_id"], capped.manifest["article_ids"])


class SelectionAndPlay(unittest.TestCase):
    def setUp(self):
        pack, bank = _fixture()
        self.edition = Edition(pack, bank, layout_seed=11, layout_limit=4)
        self.state = policy.initial_state()
        self.choice = self.edition.select(self.state, seed=7, sample_size=1)

    def test_fresh_instance_replays_a_serialized_selection(self):
        copy = Edition(*_fixture(), layout_seed=11, layout_limit=4)
        choice = json.loads(json.dumps(self.choice))
        self.assertEqual(choice["manifest_digest"], copy.manifest["digest"])
        self.assertEqual(choice["selection"]["sample_size"], 1)
        self.assertEqual(choice["selection"]["seed"], 7)
        self.state["round"] += 1
        self.assertEqual(choice["selection"]["state"], policy.initial_state())
        self.assertEqual(
            copy.play(choice, puzzle_id="probe", isolated=False),
            self.edition.play(self.choice, puzzle_id="probe", isolated=False),
        )

    def test_tampering_is_rejected_before_any_reader_runs(self):
        edits = (
            ("clue", "Altered description"),
            ("article_id", "changed"),
            ("row", 10),
            ("cue", "indirect"),
            ("variant_index", 1),
            ("topic", "changed"),
        )
        with patch.object(referee, "play") as run:
            for field, value in edits:
                changed = deepcopy(self.choice)
                changed["words"][0][field] = value
                with self.subTest(field=field), self.assertRaises(ValueError):
                    self.edition.play(changed, puzzle_id="probe")
            for field in ("edition_digest", "manifest_digest", "pool_digest", "id"):
                with self.subTest(field=field), self.assertRaises(ValueError):
                    self.edition.play({**self.choice, field: "different"}, puzzle_id="probe")
            with self.assertRaises(ValueError):
                Edition(*_fixture(), budget="10").play(self.choice, puzzle_id="probe")
            run.assert_not_called()

    def test_real_subprocesses_match_cached_readers_and_emit_exact_wire(self):
        events = []
        result = self.edition.play(
            self.choice, puzzle_id="final-1", on_attempt=lambda p, a: events.append((p, a))
        )
        self.assertEqual(result, self.edition.play(self.choice, puzzle_id="final-1", isolated=False))
        puzzle = result["puzzle"]
        self.assertEqual(check(puzzle), [])
        self.assertEqual(set(puzzle), {"grid", "puzzle_id", "news_date", "words", "plays"})
        for word in puzzle["words"]:
            self.assertEqual(
                set(word), {"id", "direction", "row", "col", "answer", "clue", "topic", "source"}
            )
            self.assertEqual(set(word["source"]), {"title", "url", "published_date"})
        self.assertEqual(
            events, [(p, a) for p in referee.PERSONAS for a in result["audits"][p]["attempts"]]
        )
        self.assertEqual(result["metrics"]["attempts"], 24)
        self.assertEqual(result["metrics"]["solved"], dict.fromkeys(referee.PERSONAS, 8))
        self.assertEqual(self.state, policy.initial_state())
        self.assertEqual(len({a["board_hash"] for a in result["audits"].values()}), 1)

    def test_board_mismatch_aborts_and_final_ids_are_strict(self):
        with (
            patch.object(referee, "play", return_value=({}, {"board_hash": "wrong"})),
            self.assertRaisesRegex(ValueError, "different board"),
        ):
            self.edition.play(self.choice, puzzle_id="probe")
        with self.assertRaisesRegex(ValueError, "final"):
            self.edition.play(self.choice, puzzle_id="final-4", isolated=False)

    def test_development_indexes_are_per_persona_and_reused(self):
        with patch.object(referee, "prepare", wraps=referee.prepare) as prepare:
            first = self.edition.play(self.choice, puzzle_id="probe", isolated=False)
            self.edition.articles.clear()
            self.edition.manifest.clear()
            second = self.edition.play(self.choice, puzzle_id="probe", isolated=False)
        self.assertEqual(first, second)
        self.assertEqual(prepare.call_count, 3)


if __name__ == "__main__":
    unittest.main()
