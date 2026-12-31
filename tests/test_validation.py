"""Contract and mutation tests on the organizer's fictional example only."""

import json
import unittest
from pathlib import Path

from creator.validation import LIMITS, check_play, scan, validate
from init.check_puzzle import check

SAMPLE = Path(__file__).resolve().parents[1] / "init" / "sample_puzzle.json"


def sample():
    return json.loads(SAMPLE.read_text(encoding="utf-8"))


class ValidationTests(unittest.TestCase):
    def test_original_sample(self):
        puzzle = sample()
        self.assertEqual(check(puzzle), [])
        self.assertIsNone(validate(puzzle, final=True))
        for run, word in zip(scan(puzzle["grid"]), puzzle["words"], strict=True):
            self.assertEqual(run, {key: word[key] for key in run})

    def test_order_is_by_cell_even_if_list_reversed(self):
        puzzle = sample()
        puzzle["words"].reverse()
        puzzle["plays"].reverse()
        validate(puzzle)

    def test_ids_and_dates(self):
        puzzle = sample()
        puzzle["puzzle_id"] = "internal-run-735"
        validate(puzzle)
        with self.assertRaisesRegex(ValueError, "final"):
            validate(puzzle, final=True)
        for i in (1, 2, 3):
            puzzle["puzzle_id"] = f"final-{i}"
            validate(puzzle, final=True)
        for field, values in (
            ("puzzle_id", ("", None, "   ", 22)),
            (
                "news_date",
                ("20261230", "2026-W53-3", "2026-02-29", None, True, "2026-12-29"),
            ),
        ):
            for value in values:
                with (
                    self.subTest(field=field, value=value),
                    self.assertRaises(ValueError),
                ):
                    validate({**sample(), field: value})

    def test_malformed_structures_always_raise_value_error(self):
        for bad in (None, False, [], 1, {}, "text"):
            with self.subTest(value=bad), self.assertRaises(ValueError):
                validate(bad)
            for field in ("grid", "plays", "words"):
                with (
                    self.subTest(field=field, value=bad),
                    self.assertRaises(ValueError),
                ):
                    validate({**sample(), field: bad})
        for section in (
            (),
            ("words", 0),
            ("words", 0, "source"),
            ("plays", 0),
            ("plays", 0, "attempts", 0),
        ):
            puzzle = sample()
            obj = puzzle
            for key in section:
                obj = obj[key]
            for field in list(obj):
                original = obj.pop(field)
                with (
                    self.subTest(section=section, field=field),
                    self.assertRaises(ValueError),
                ):
                    validate(puzzle)
                obj[field] = original

    def test_word_fields(self):
        for field, values in (
            ("id", (None, "2D", "1A", [], "")),
            ("direction", ("across", "DOWN", [])),
            ("row", (0, True, 1.0, "1")),
            ("col", (2, 1.0, "1")),
            ("answer", ("TRAILERS", "WICKET", "trailer")),
            (
                "clue",
                ("Tr-ail Er", "", "   ", ["trailer"], "Lost trail, erratic route"),
            ),
            ("topic", ("weather", [], "SPORTS")),
            ("source", (False, {}, None)),
        ):
            for value in values:
                puzzle = sample()
                puzzle["words"][0][field] = value
                with (
                    self.subTest(field=field, value=value),
                    self.assertRaises(ValueError),
                ):
                    validate(puzzle)

    def test_bad_source_fields(self):
        for field, values in (
            ("title", (" ", None)),
            (
                "url",
                (
                    "http",
                    "https://",
                    "https:///story",
                    [],
                    "https://a:b",
                    "ftp://site.org",
                    "https://site.org:99999",
                    "https://ab cd",
                    "https://a@b.com",
                    "https://foo..org",
                    "https://[",
                    "https://-broken.org",
                    "https://ab\ncd",
                ),
            ),
            ("published_date", ("2026-12-30T03:45:00Z", "2026-12-29", None)),
        ):
            for value in values:
                puzzle = sample()
                puzzle["words"][0]["source"][field] = value
                with (
                    self.subTest(field=field, value=value),
                    self.assertRaises(ValueError),
                ):
                    validate(puzzle)

    def test_stronger_than_starter(self):
        for mutation in ("truncated", "repeated", "empty clue", "invalid URL"):
            puzzle = sample()
            play = puzzle["plays"][0]
            if mutation == "truncated":
                play.update(attempts=[], gave_up=False, words_solved=0)
            elif mutation == "repeated":
                play["attempts"].insert(0, play["attempts"][0])
            elif mutation == "empty clue":
                puzzle["words"][0]["clue"] = ""
            else:
                puzzle["words"][0]["source"]["url"] = "http"
            with self.subTest(case=mutation):
                self.assertEqual(check(puzzle), [])
                with self.assertRaises(ValueError):
                    validate(puzzle)

    def test_plays(self):
        for field, values in (
            ("persona", ("entertainment_fan", [], "avid_sports_fan")),
            ("words_solved", (True, 5.0, 4, "5")),
            ("gave_up", (1, None, False)),
            ("attempts", (None, [None], [{"word": "9A", "guess": ""}], [])),
        ):
            for value in values:
                puzzle = sample()
                puzzle["plays"][0][field] = value
                with (
                    self.subTest(field=field, value=value),
                    self.assertRaises(ValueError),
                ):
                    validate(puzzle)

    def test_stopping_policy_and_reset(self):
        answers = {str(i): "NEWS" for i in range(8)}
        for persona, threshold in LIMITS.items():
            attempts = [{"word": key, "guess": ""} for key in answers]
            play = {
                "persona": persona,
                "words_solved": 0,
                "gave_up": True,
                "attempts": attempts[:threshold],
            }
            check_play(play, persona, answers)
            play["attempts"] = attempts[: threshold + 1]
            with self.assertRaisesRegex(ValueError, "kept playing"):
                check_play(play, persona, answers)
            play["attempts"] = attempts
            for i, attempt in enumerate(attempts):
                if i % threshold == threshold - 1:
                    attempt["guess"] = "NEWS"
                    play["words_solved"] += 1
                else:
                    attempt["guess"] = "READ"
            play["gave_up"] = False
            check_play(play, persona, answers)
        puzzle = sample()
        puzzle["plays"][0]["gave_up"] = False  # stops on its very last slot
        with self.assertRaisesRegex(ValueError, "gave_up"):
            validate(puzzle)

    def test_guesses_and_confirmed_crossings(self):
        puzzle = sample()
        attempt = puzzle["plays"][0]["attempts"][5]  # SINGER, known only from MERGER
        attempt["guess"] = "EDITOR"  # other valid-length guesses count as misses
        validate(puzzle)
        for guess in ("too long", "a", 0, None, "EDITOR ", "editor", ["EDITOR"]):
            attempt["guess"] = guess
            with self.subTest(guess=guess), self.assertRaises(ValueError):
                validate(puzzle)
        puzzle = sample()
        # The sports play already confirmed ALBUM, so B at the start of BUDGET is known.
        puzzle["plays"][0]["attempts"][6]["guess"] = "MONEYX"
        with self.assertRaisesRegex(ValueError, "confirmed crossing"):
            validate(puzzle)
