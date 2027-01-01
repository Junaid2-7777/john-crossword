"""Model-free checks for sentence-level clues in their article context."""

import re
import unittest
from collections import Counter

from creator import clips, phrases, terms
from creator.syntax import Sentence, Token


def sentence(text, *, field="body", subject=0, lemma="", people=(), extra=""):
    """Annotate a simple subject, verb and complement without running a parser."""
    tokens = []
    verb = subject + 1
    for i, m in enumerate(re.finditer(r"\S+", text)):
        word = m[0]
        tag = "NNP" if word[0].isupper() else "NN"
        dep, head = "dobj", verb
        if i < subject:
            dep, head = "compound", subject
        elif i == subject:
            dep = "nsubj"
        elif i == verb:
            tag, dep = "VBD", "ROOT"
        entity = "PERSON" if i in people else ""
        tokens.append(
            Token(word, m.start(), m.end(), tag, dep, head, entity, lemma if i == verb else "")
        )
    return Sentence(field, text + extra, tokens)


class WordingTest(unittest.TestCase):
    def test_gaps_disambiguate_the_person_named_in_the_headline(self):
        header = sentence("Ravi Reed wins the York Open", field="title", subject=1)
        first = sentence("Ravi Reed won the York Open", subject=1, people=(0, 1))
        second = sentence("Nila Reed won the Coast Open", subject=1, people=(0, 1))
        rows = clips.proposals([header, first, second], {"REED", "NILA"})
        self.assertEqual({r["evidence"] for r in rows["REED"]}, {header.text, first.text})
        self.assertEqual([r["evidence"] for r in rows["NILA"]], [second.text])
        header = sentence("Reed wins the York Open", field="title")
        self.assertFalse(clips.proposals([header, first, second], {"REED"})["REED"])

    def test_single_person_tag_does_not_disqualify_a_product_family(self):
        title = sentence("Nimbus Cloud opens in Delhi", field="title")
        body = sentence("Nimbus Cloud opened in Delhi", people=(0, 1), extra=". Nimbus Media followed.")
        self.assertTrue(clips.proposals([title, body], {"NIMBUS"})["NIMBUS"])

    def test_named_predicate_cannot_switch_to_another_person(self):
        row = sentence("Ravi Reed won the York Open", subject=1, people=(0, 1), lemma="win")
        article = {"title": "Ravi Reed wins", "body": row.text, "topic": "sports"}
        self.assertTrue(phrases.proposals(article, [row])["REED"])
        article["title"] = "Nila Reed wins"
        self.assertFalse(phrases.proposals(article, [row]).get("REED"))

    def test_blocked_seats_in_unparsed_text_exclude_monetary_gaps_only(self):
        for amount in ("Rs 8 crore", "₹8 crore", "$700000"):
            with self.subTest(amount=amount):
                title = sentence(f"Violet earns {amount} in Delhi theatres", field="title")
                self.assertTrue(clips.proposals([title], {"VIOLET"})["VIOLET"])
                body = sentence(
                    "Violet opens in Delhi on Friday", extra=". The total includes blocked seats."
                )
                rows = clips.proposals([title, body], {"VIOLET"})["VIOLET"]
                self.assertEqual([r["evidence"] for r in rows], [body.text])

    def test_qualified_price_is_excluded_from_a_typed_predicate(self):
        row = sentence("Apple sold tickets for Rs 8 crore in Goa", lemma="sell")
        article = {"title": row.text, "body": row.text, "topic": "current_affairs"}
        self.assertTrue(phrases.proposals(article, [row])["APPLE"])
        article["body"] += ". The total includes blocked seats."
        self.assertFalse(phrases.proposals(article, [row]).get("APPLE"))

    def test_boilerplate_or_unresolved_attribution_is_not_a_standalone_fact(self):
        for text in (
            "Milton and Reed did not immediately respond to requests for comment",
            "The Commission said Violet's proposal came very late",
            "The council declined to comment on Milton",
            "Sources differ on the Nimbus Cloud",
        ):
            with self.subTest(text=text):
                self.assertFalse(clips._acceptable(text, len(text.split())))
        self.assertTrue(clips._acceptable("Milton and Reed won the York Open", 7))


class StoryScreenTest(unittest.TestCase):
    def story(self, tail):
        lead = "The Orion project added a new route in Goa. " * 10
        self.assertGreater(len(lead), 380)
        return {
            "id": "sample",
            "topic": "current_affairs",
            "title": "Orion opens a route in Goa",
            "body": lead + tail,
            "citations": [],
        }

    def test_violence_or_sensitive_allegation_beyond_the_lead(self):
        for tail in (
            "A drone struck the depot.",
            "An attack was carried out with military drones.",
            "A witness heard gunfire outside the building.",
            "The authorities alleged illegal procedures at the clinic.",
            "The patients accused the clinic of misconduct.",
            "The prosecution of A. Reed in a gold theft case followed.",
        ):
            with self.subTest(tail=tail):
                article = self.story(tail)
                self.assertFalse(terms.allowable(article))
                self.assertEqual(terms.options(article, Counter()), [])

    def test_unrelated_or_nonviolent_uses_stay_eligible(self):
        for tail in (
            "Rail workers called a strike. Drones mapped a new route.",
            "The team won the shooting competition.",
            "The reservoir fell to its dead storage level.",
            "The clinic introduced new appointment times.",
            "Officials alleged delays. A separate panel reviews money laundering.",
        ):
            with self.subTest(tail=tail):
                article = self.story(tail)
                self.assertIn("ORION", {row["answer"] for row in terms.options(article, Counter())})


if __name__ == "__main__":
    unittest.main()
