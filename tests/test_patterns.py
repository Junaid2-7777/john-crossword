"""Synthetic, model-free checks on directional facts and abstentions."""

import re
import unittest
from collections import Counter

from creator.patterns import propose
from creator.terms import options


def drafts(body, answer, *, topic="sports", title="", kind="name"):
    article = {"title": title, "body": body, "topic": topic}
    return propose(article, {"answer": answer, "kind": kind})


def clues(*args, **kwargs):
    return [row["clue"] for row in drafts(*args, **kwargs)]


class PatternsTest(unittest.TestCase):
    def test_options_evidence_and_repeatability(self):
        sentence = "Coast Stars captain Ravi Ford scored 88 off 71 balls."
        story = {
            "id": "fiction",
            "title": "Ford steers Coast Stars to victory",
            "body": f"A tense match.\n\n{sentence} Ford led the chase.",
            "topic": "sports",
            "citations": ["https://example.org/fiction"],
        }
        entry = next(e for e in options(story, Counter()) if e["answer"] == "FORD")
        rows = propose(story, entry)
        self.assertEqual({d["rule"] for d in rows}, {"batting", "role_name"})
        self.assertEqual(len(rows), len({d["clue"] for d in rows}))
        for row in rows:
            self.assertEqual(set(row), {"clue", "rule", "quality", "evidence"})
            self.assertEqual(row["evidence"], sentence)
            self.assertTrue(0 <= row["quality"] <= 1)
            self.assertTrue(4 <= len(row["clue"].split()) <= 14)
            self.assertNotIn("FORD", re.sub("[^A-Z]", "", row["clue"].upper()))
        rows[0]["clue"] = "changed"
        self.assertNotIn("changed", [d["clue"] for d in propose(story, entry)])

    def test_roles_and_printed_name_order(self):
        story = "Former India captain Ravi Ford took the trophy."
        self.assertEqual(clues(story, "FORD"), ["Former India captain Ravi"])
        self.assertEqual(clues(story, "RAVI"), ["Before Ford in the former India captain's name"])
        self.assertEqual(clues(story, "CAPTAIN"), [])
        story = "Health Minister Rane Meera opened a clinic."
        self.assertEqual(clues(story, "MEERA"), ["After Rane in the health minister's name"])
        story = "Coast Party district president Ray Vidya Devi spoke."
        self.assertEqual(
            clues(story, "RAY"), ["Before Vidya Devi in the Coast Party district president's name"]
        )

    def test_different_people_with_the_same_name_part(self):
        story = "Ravi Reed scored 71 off 40 balls. Nila Reed scored 84 off 51 balls."
        self.assertFalse(clues(story, "REED", title="Reed powers the chase"))
        self.assertEqual(
            clues(story, "REED", title="Ravi Reed powers the chase"),
            ["Ravi who made 71 off 40 balls"],
        )
        self.assertFalse(clues(story, "REED", title="Ravi Reed and Nila Reed score fifties"))
        story = "Nila Reed scored 71 off 40 balls. Nila Rao scored 84 off 51 balls."
        self.assertFalse(clues(story, "NILA", title="Nila leads the chase"))

    def test_apposition_requires_an_identified_affiliation(self):
        for phrase in ("the captain of Coast Stars", "a Coast Stars captain"):
            with self.subTest(phrase=phrase):
                story = f"Ravi Ford, {phrase}, took the trophy."
                self.assertEqual(clues(story, "FORD"), ["Coast Stars captain Ravi"])
        self.assertEqual(clues("Ravi Ford, a visitor, met the Coast Stars captain.", "FORD"), [])

    def test_initials_and_former_offices(self):
        current = "Goa Chief Minister D.K. Rane opened the museum."
        self.assertIn("D.K.", clues(current, "RANE", topic="current_affairs")[0])
        self.assertIn("State with D.K. Rane as chief minister", clues(current, "GOA"))
        self.assertEqual(clues("Former " + current, "GOA"), [])
        self.assertEqual(clues("Deputy Chief Minister Riva Das visited.", "DAS"), [])
        self.assertEqual(clues("Tamil Nadu Chief Minister Riva visited.", "RIVA"), [])
        self.assertEqual(clues("Chief Minister C. Jo Ravi spoke.", "RAVI"), [])

    def test_concrete_type_and_title_are_distinct(self):
        story = "The Indigo Road, a 16-minute short film set in Delhi, won."
        self.assertEqual(
            clues(story, "FILM", topic="entertainment"),
            ["Medium of The Indigo Road, a 16-minute short"],
        )
        self.assertFalse(clues("The Hindi film The Indigo Road won.", "FILM", topic="entertainment"))

    def test_direction_in_team_results(self):
        text = "Sydney Stars beat Melbourne Lions by five wickets."
        self.assertEqual(clues(text, "STARS"), ["Sydney side that beat Melbourne Lions by five wickets"])
        self.assertEqual(
            clues(text, "LIONS"), ["Melbourne side that lost to Sydney Stars by five wickets"]
        )
        self.assertEqual(clues("Tamil Nadu beat Madhya Pradesh by 21 runs.", "PRADESH"), [])
        self.assertEqual(clues("Anya Reed beat Isha Ross 5-0 to win the boxing final.", "ROSS"), [])

    def test_sport_and_headline_evidence(self):
        title = "France beat India 2-1 in the team squash semifinal"
        row = drafts("", "SQUASH", title=title)[0]
        self.assertEqual(row["clue"], "Sport in which France beat India 2-1")
        self.assertEqual(row["evidence"], title)
        self.assertIn("Side that beat India 2-1 in squash", clues("", "FRANCE", title=title))

    def test_cricket_batting_and_bowling(self):
        self.assertIn("unbeaten on 78", clues("Isha Ray made 78 not out.", "RAY")[0])
        self.assertIn("took four for 31", clues("Ravi Ford took four wickets for 31 runs.", "FORD")[0])
        self.assertIn("79 balls", clues("Isha Ray hit a 79-ball century.", "CENTURY")[0])
        self.assertFalse(clues("Isha Ray took four catches for West Town.", "RAY"))

    def test_result_context_keeps_the_competition_and_direction(self):
        text = "England beat France by 18 runs in the U-19 Women's World Cup final."
        self.assertEqual(
            clues(text, "RUNS"), ["England won the U-19 Women's World Cup final by 18 of these"]
        )
        text = "The Bay Stars beat the Port Cats 19-11 in the Coast Tennis League."
        self.assertEqual(clues(text, "CATS"), ["Coast Tennis League side beaten 19-11 by Bay Stars"])
        self.assertEqual(clues(text, "STARS"), ["Coast Tennis League side that beat Port Cats 19-11"])
        text = "France beat India 2-1 in the team squash championships in Boston."
        self.assertEqual(clues(text, "SQUASH"), ["Sport in which France beat India 2-1 in Boston"])

    def test_hosts_and_contracts_are_explicit(self):
        text = "League leaders Arsenal host Coast Stars in the final round."
        self.assertEqual(clues(text, "ARSENAL"), ["League leaders hosting Coast Stars"])
        self.assertFalse(clues(text.replace("host", "visit"), "ARSENAL"))
        text = "Ravi Reed signed a two-year deal worth $9 million with Premier League side Bay Stars."
        self.assertEqual(clues(text, "REED"), ["Ravi whose Bay Stars deal was worth $9 million"])
        self.assertFalse(clues(text.replace("signed", "could sign"), "REED"))

    def test_programme_or_date_identifies_the_festival(self):
        first = "The two-day Indigo festival in Pune runs from 8 to 9 June 2026, with readings and workshops."
        self.assertEqual(
            clues(first, "INDIGO", topic="entertainment"),
            ["Pune festival with readings and workshops"],
        )
        last = "The two-day Indigo festival in Pune ended on Sunday, 9 June."
        self.assertEqual(
            clues(last, "INDIGO", topic="entertainment"),
            ["Two-day festival in Pune that ended on 9 June"],
        )

    def test_trailer_is_the_preview_and_not_an_instruction(self):
        text = "In June the cast of Violet watched the film's trailer play on North Tower in London."
        self.assertEqual(
            clues(text, "TRAILER", topic="entertainment"), ["Violet preview shown on North Tower"]
        )

    def test_uncertain_negative_and_sensitive_sentences(self):
        result = "France beat India 2-1 in squash"
        for text in (
            "France could beat India 2-1 in squash.",
            "France did not beat India 2-1 in squash.",
            result + " if the officials accept the appeal.",
            result + ", an unconfirmed report says.",
            result + " after an injury.",
            result + "?",
        ):
            with self.subTest(text=text):
                self.assertEqual(clues(text, "FRANCE"), [])

    def test_character_and_cast_do_not_switch_names(self):
        role = "Riya Das returns as Maya."
        self.assertIn("who plays Maya", clues(role, "DAS", topic="entertainment")[0])
        self.assertFalse(clues(role, "MAYA", topic="entertainment"))
        cast = "Violet, starring Riya Das, was released in theatres on 6 June 2026."
        self.assertEqual(
            clues(cast, "VIOLET", topic="entertainment"), ["Riya Das film released on 6 June"]
        )

    def test_release_and_screening_plans_keep_future_tense(self):
        story = "The award-winning Tulu film Violet will be shown at Coast Cinemas in Mumbai."
        self.assertIn("set to screen", clues(story, "VIOLET", topic="entertainment")[0])
        self.assertIn("Language of", clues(story, "TULU", topic="entertainment")[0])
        self.assertIn("set for Violet", clues(story, "MUMBAI", topic="entertainment")[0])
        story = "Violet will premiere on StreamBox on December 24."
        self.assertIn("set to carry Violet", clues(story, "STREAMBOX", topic="entertainment")[0])

    def test_gross_sales_and_disputed_figures(self):
        text = "Riya Das's film Violet has crossed Rs 8 crore in gross advance bookings in India."
        self.assertIn("over Rs 8 crore in Indian gross", clues(text, "VIOLET", topic="entertainment")[0])
        self.assertFalse(
            clues(text + " The figure includes blocked seats.", "VIOLET", topic="entertainment")
        )
        text = "Two trackers differ on Violet's advance bookings."
        self.assertFalse(clues(text, "VIOLET", topic="entertainment"))

    def test_dates_survive_qualified_sales_figures(self):
        text = (
            "Riya Das's film Violet has crossed Rs 8 crore in gross advance bookings "
            "ahead of its 17 June 2027 release. Some seats were blocked."
        )
        self.assertEqual(
            clues(text, "VIOLET", topic="entertainment"), ["Riya Das's film due out on 17 June"]
        )
        text = "Directed by Priya Rao, Violet was released in theatres on November 5."
        self.assertEqual(
            clues(text, "VIOLET", topic="entertainment"), ["Priya Rao film released on November 5"]
        )
        self.assertFalse(clues(text.replace("was", "may be"), "VIOLET", topic="entertainment"))

    def test_abbreviation_needs_matching_initials(self):
        text = "The National Cricket League (NCL) starts in Goa."
        rows = clues(text, "NCL", kind="abbreviation")
        self.assertEqual(rows, ["National Cricket League, in initials"])
        self.assertFalse(clues(text.replace("NCL", "NPC"), "NPC", kind="abbreviation"))
        self.assertFalse(clues("India captain Ravi Ford took the trophy.", "FORD", kind="abbreviation"))

    def test_direction_of_purchase_and_price(self):
        text = "ABC bought the company Lumia for $2.4 billion in cash."
        opts = {"topic": "current_affairs"}
        self.assertIn("Company acquired by ABC for $2.4 billion", clues(text, "LUMIA", **opts))
        self.assertIn(
            "Initials of Lumia's $2.4 billion buyer", clues(text, "ABC", kind="abbreviation", **opts)
        )
        self.assertFalse(clues(text.replace("bought", "plans to buy"), "LUMIA", **opts))

    def test_normalised_leaks_and_ambiguous_names(self):
        # "captain Ravi" contains NRA across the word boundary.
        self.assertFalse(clues("Coast Stars captain Ravi Nra won the toss.", "NRA"))
        story = "Coast Stars captain Ravi Ford spoke. Coast Stars captain Ravi Reed agreed."
        self.assertFalse(clues(story, "FORD"))
        self.assertFalse(clues(story, "REED"))


if __name__ == "__main__":
    unittest.main()
