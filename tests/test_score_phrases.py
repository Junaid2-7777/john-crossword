"""A game within a match must never be presented as its entire score."""

import re
import unittest

from creator import patterns, phrases
from creator.syntax import Sentence, Token


def _player_clues(result, *, verb="beat", lemma="beat"):
    # As in the saved parser output, dashes and commas are distinct tokens,
    # and offsets refer to the whole article rather than to the sentence.
    prefix = "The tournament opened in York. "
    text = f"Ravi Reed {verb} {result}."
    body = prefix + text
    tokens = []
    for i, m in enumerate(re.finditer(r"\w+|[^\w\s]", text)):
        word = m[0]
        tag, dep, head = "NNP" if word[0].isupper() else "NN", "dobj", 2
        if i == 0:
            dep, head = "compound", 1
        elif i == 1:
            dep = "nsubj"
        elif i == 2:
            tag, dep = "VBD", "ROOT"
        elif word.isdigit():
            tag = "CD"
        elif not word.isalpha():
            tag, dep = word, "punct"
        elif word in {"in", "on"}:
            tag, dep = "IN", "prep"
        start, end = m.start() + len(prefix), m.end() + len(prefix)
        entity = "PERSON" if i < 2 else ""
        tokens.append(Token(word, start, end, tag, dep, head, entity, lemma if i == 2 else ""))
    article = {"title": "Ravi Reed wins in York", "body": body, "topic": "sports"}
    drafts = phrases.proposals(article, [Sentence("body", body, tokens)])
    return [(draft["clue"], draft["evidence"]) for draft in drafts.get("REED", ())]


def _team_clues(score):
    story = {"title": f"France beat Spain {score}", "body": "", "topic": "sports"}
    return [
        draft["clue"]
        for answer in ("FRANCE", "SPAIN")
        for draft in patterns.propose(story, {"answer": answer, "kind": "name"})
    ]


class ScorePhraseTests(unittest.TestCase):
    def test_both_games_survive_trimming_the_venue_and_date(self):
        result = "reigning world champion Alex Lane 21-12, 21-13 in York on Friday, 11 December"
        self.assertEqual(
            _player_clues(result),
            [
                (
                    "Ravi who beat reigning world champion Alex Lane 21-12, 21-13",
                    f"Ravi Reed beat {result}.",
                )
            ],
        )

    def test_score_sequence_stays_intact_or_single_margin_template_abstains(self):
        for score in ("4-6, 6-2, 6-3", "4–6, 6–2 and 6–3", "21-18,21-19", "21-18 21-19"):
            with self.subTest(score=score):
                self.assertEqual(
                    _player_clues(f"Alex Lane {score}, reaching the final"),
                    [
                        (
                            f"Ravi who beat Alex Lane {score}",
                            f"Ravi Reed beat Alex Lane {score}, reaching the final.",
                        )
                    ],
                )
                self.assertFalse(_team_clues(score))

    def test_long_or_parenthesized_scores_never_leave_a_partial_result(self):
        for score in ("7-6(5), 6-1", "6-4, 7-6 (7-5)", "6-3, 2-6, 6-4, 2-6, 7-5", "6-4, 7 - 5"):
            with self.subTest(score=score):
                self.assertFalse(_player_clues(f"reigning world champion Alex Lane {score}"))
                self.assertFalse(_team_clues(score))

    def test_single_scores_and_an_ordinary_following_comma_still_work(self):
        for score in ("2-1", "2–1"):
            for suffix in ("", ", earning a place in the final", ", 12 days after qualifying"):
                with self.subTest(score=score, suffix=suffix):
                    self.assertEqual(
                        _player_clues(f"Alex Lane {score}{suffix}")[0][0],
                        f"Ravi who beat Alex Lane {score}",
                    )
                    self.assertEqual(
                        _team_clues(score + suffix),
                        [f"Side that beat Spain {score}", f"Side that was beaten {score} by France"],
                    )

    def test_different_matches_in_one_sentence_do_not_form_a_score_sequence(self):
        self.assertEqual(
            _team_clues("3-1, while Ireland beat Canada 4-2"),
            ["Side that beat Spain 3-1", "Side that was beaten 3-1 by France"],
        )

    def test_regular_clause_comma_and_a_date_are_still_boundaries(self):
        for suffix in (", securing the title", ", 11 December", ", 2026-27 season opener"):
            with self.subTest(suffix=suffix):
                self.assertEqual(
                    _player_clues("the York Open" + suffix, verb="won", lemma="win")[0][0],
                    "Ravi who won the York Open",
                )


if __name__ == "__main__":
    unittest.main()
