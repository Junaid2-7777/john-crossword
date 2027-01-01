"""Test the wording pipeline on a public practice date and small synthetic records."""

import copy
import json
import tempfile
import unittest
from collections import Counter
from pathlib import Path

from creator import bank, clips, events, policy, syntax, terms
from engine.edition import Edition
from news import edition
from solver.reader import candidate_spans


def reseal(record):
    record["digest"] = edition.digest({k: v for k, v in record.items() if k != "digest"})


class BankTests(unittest.TestCase):
    def test_single_uncorroborated_token_is_not_enough_to_flag_a_person(self):
        def sentence(*pairs):
            return syntax.Sentence(
                "body", "", [syntax.Token(s, 0, 1, "NNP", "nsubj", 0, tag, "") for s, tag in pairs]
            )

        s = [
            sentence(("Sam", "PERSON"), ("Taylor", "PERSON"), ("Paris", "GPE")),
            sentence(("Lee", "PERSON"), ("and", ""), ("Roy", "PERSON")),
            sentence(("Lee", "PERSON")),
        ]
        self.assertEqual(bank._people(s), {"SAM", "TAYLOR", "LEE"})

    @classmethod
    def setUpClass(cls):
        cls.pack = edition.load("2026-12-18")
        cls.syntax = syntax.load(cls.pack)
        cls.bank = bank.compile_bank(cls.pack, cls.syntax)
        cls.articles = {a["id"]: a for a in cls.pack["articles"]}

    def test_every_answer_and_clue_can_be_traced(self):
        bank.verify(self.pack, self.bank)
        words = set()
        owners = {}
        for entry in self.bank["candidates"]:
            page = self.articles[entry["article_id"]]
            word = entry["answer"]
            self.assertNotIn(word, words)
            words.add(word)
            self.assertEqual(page["topic"], entry["topic"])
            for field in ("title", "body"):
                i, j = entry["span"][field]
                self.assertEqual(page[field][i:j].upper(), word)
                self.assertIn((word, i, j), candidate_spans(page[field]))
            for variant in entry["variants"]:
                span = variant["evidence"]
                text = page[span["field"]][span["start"] : span["end"]]
                self.assertIn(word, text.upper())
                self.assertNotIn(
                    word.lower(), "".join(c.lower() for c in variant["clue"] if c.isalpha())
                )
                self.assertEqual(owners.setdefault(variant["clue"], word), word)
                if "___" in variant["clue"]:
                    left, right = variant["clue"].split("___")
                    self.assertIn(left.upper() + word + right.upper(), text.upper())
        self.assertGreater(len(words), 100)
        self.assertGreater(self.bank["stats"]["paired"], 12)
        self.assertEqual(
            set(self.bank["stats"]["topics"]), {"sports", "entertainment", "current_affairs"}
        )

    def test_reading_edition_and_syntax_must_agree(self):
        with self.assertRaises(ValueError):
            bank.compile_bank(self.pack, {**self.syntax, "edition_digest": "other"})
        altered = copy.deepcopy(self.syntax)
        page = next(x for x in altered["syntax"].values() if x["body"])
        page["body"][0][0][0] = -1
        reseal(altered)
        with self.assertRaisesRegex(ValueError, "span"):
            syntax.verify(self.pack, altered)

    def test_changed_proof_and_spelling_fail_after_rehash(self):
        for kind in ("answer", "source", "cue"):
            with self.subTest(kind=kind):
                changed = copy.deepcopy(self.bank)
                entry = changed["candidates"][0]
                variant = entry["variants"][0]
                if kind == "answer":
                    entry["span"]["title"][0] += 1
                elif kind == "source":
                    variant["evidence"]["end"] = variant["evidence"]["start"]
                else:
                    variant["cue"] = "altered"
                reseal(changed)
                with self.assertRaises(ValueError):
                    bank.verify(self.pack, changed)

    def test_frozen_day_round_trip_and_modified_files(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            bank.store(self.pack, self.bank, root)
            rebuilt = bank.load(self.pack, root)
            self.assertEqual(self.bank, rebuilt)
            modified = copy.deepcopy(self.bank)
            modified["analysis_digest"] = "different"
            reseal(modified)
            with self.assertRaises(FileExistsError):
                bank.store(self.pack, modified, root)
            self.assertEqual(bank.load(self.pack, root), rebuilt)
            modified["candidates"].reverse()
            with self.assertRaises(ValueError):
                bank.verify(self.pack, modified)

    def test_approved_puzzle_matches_between_execution_modes(self):
        edition_obj = Edition(self.pack, self.bank, layout_limit=64)
        choice = edition_obj.select(policy.initial_state(), seed=13)
        baseline = edition_obj.play(choice, puzzle_id="unit", isolated=False)
        isolated = edition_obj.play(json.loads(json.dumps(choice)), puzzle_id="unit")
        self.assertEqual(isolated, baseline)
        self.assertEqual(len({v["board_hash"] for v in baseline["audits"].values()}), 1)
        self.assertLessEqual(sum("___" in w["clue"] for w in choice["words"]), 2)
        emitted = [w["clue"].lower() for w in choice["words"]]
        self.assertLessEqual(sum("last name" in s or "first name" in s for s in emitted), 2)

    def test_invalid_grammar_before_ranking(self):
        entry = {"answer": "SILVER"}
        sentence = "The Silver Cup goes to the winner in Derby."
        article = {"title": sentence, "body": sentence}
        good = {"clue": "Colour of the Cup in Derby", "evidence": sentence, "rule": "test", "quality": 1}
        self.assertEqual(bank._variant(article, entry, good)["cue"], "direct")
        for change in (
            {"clue": "The sil v-er Cup in Derby"},
            {"clue": "The Cup in Derby in 2035"},
            {"clue": "Which ___ Cup is in Derby"},
            {"clue": "Where in Derby"},
            {"evidence": "An invented Silver Cup in Derby"},
            {"quality": 1.1},
            {"clue": "A title without supporting detail"},
        ):
            with self.subTest(change=change), self.assertRaises(ValueError):
                bank._variant(article, entry, {**good, **change})

    def test_clips_refuse_attribution_and_only_numerical_anchors(self):
        self.assertFalse(clips._acceptable("News18 local media reported the date", 6))
        self.assertFalse(clips._acceptable("Officials at example.org reported the figure", 6))
        self.assertFalse(clips._acceptable("Apple warns staff amid a severe accident", 7))
        self.assertFalse(clips._acceptable("Before lunch", 2))

    def test_related_event_across_desks_does_not_get_two_slots(self):
        stories = [
            {
                "id": "q",
                "title": "Meridian actor visits Dubai",
                "body": "Ravi Kumar praised Meridian during a trailer event at Burj Khalifa.",
            },
            {
                "id": "b",
                "title": "Dubai hosts Meridian premiere",
                "body": "The trailer for Meridian played on Burj Khalifa as Ravi Kumar watched.",
            },
            {
                "id": "a",
                "title": "Dubai hosts football final",
                "body": "England won the football final in Dubai against France.",
            },
        ]
        mapping = events.group(stories)
        self.assertEqual(mapping, events.group(stories[::-1]))
        self.assertEqual(mapping["q"], mapping["b"])
        self.assertNotEqual(mapping["a"], mapping["b"])

    def test_parser_misread_cases_on_known_practice_text(self):
        # These labels were once emitted by a fallible generic tagger.
        wrong = (
            "City that outskirts",
            "Country that lost Asa Tribe",
            "Perth who beat",
            "Siddaramaiah who advises Siddaramaiah",
        )
        for day in ("2026-12-18", "2026-12-19", "2026-12-20"):
            pack = edition.load(day)
            book = self.bank if day == self.pack["date"] else bank.compile_bank(pack, syntax.load(pack))
            for item in book["candidates"]:
                for v in item["variants"]:
                    text = v["clue"]
                    self.assertFalse(text.startswith(wrong))
                    self.assertFalse(
                        text.endswith((" price of Rs", " has emerged", " is described", " such"))
                    )
                    if v["rule"].endswith("_gap"):
                        self.assertEqual(item["kind"], "name")
                    if v["rule"] == "named_subject":
                        span = v["evidence"]
                        article = next(a for a in pack["articles"] if a["id"] == item["article_id"])
                        sentence = article[span["field"]][span["start"] : span["end"]]
                        self.assertIn(text.split(" who ")[0], sentence)

    def test_term_screen_rejects_obscure_unconfirmed_and_sensitive_text(self):
        name = "Meridian"
        page = {
            "id": "a",
            "title": f"{name} opens new office in York",
            "body": f"Banking group {name} opens a new office in York. {name} has a second branch.",
            "topic": "current_affairs",
            "citations": ["https://example.org"],
        }
        candidates = terms.options(page, Counter())
        self.assertIn("MERIDIAN", {w["answer"] for w in candidates})
        self.assertFalse(
            terms.options({**page, "title": f"{name} allegedly opens new office"}, Counter())
        )
        self.assertFalse(terms.options({**page, "topic": "other"}, Counter()))


if __name__ == "__main__":
    unittest.main()
