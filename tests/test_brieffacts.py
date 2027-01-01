"""Invented current-affairs reports for the deterministic fact writer."""

import re
import unittest
from collections import Counter

from creator.brieffacts import propose
from creator.terms import options


def clues(text, answer, kind="name", topic="current_affairs"):
    rows = propose({"title": "", "body": text, "topic": topic}, {"answer": answer, "kind": kind})
    return [d["clue"] for d in rows]


class BriefFactsTest(unittest.TestCase):
    def test_source_and_term_contract(self):
        fact = "Samsung has launched the Nova 8 in Japan, its first phone with a 7,500mAh battery."
        story = {
            "title": "Nova 8 battery arrives in Japan",
            "body": f"Sales are open.\n\n{fact} The battery was tested in Japan.",
            "topic": "current_affairs",
            "id": "sample",
            "citations": [],
        }
        terms = {e["answer"]: e for e in options(story, Counter())}
        for answer in ("BATTERY", "JAPAN"):
            row = propose(story, terms[answer])[0]
            self.assertEqual(set(row), {"clue", "evidence", "rule", "quality"})
            self.assertEqual(row["evidence"], fact)
            self.assertTrue(0 <= row["quality"] <= 1)
            self.assertNotIn(answer, re.sub("[^A-Z]", "", row["clue"].upper()))
            row.clear()
            self.assertTrue(propose(story, terms[answer])[0])
        self.assertEqual(clues(fact, "JAPAN", topic="sports"), [])

    def test_property_stays_with_its_model(self):
        text = "The Z40 has a 5,100mAh battery, and the Z50 has a 6,400mAh battery."
        rows = clues(text, "BATTERY", "noun")
        self.assertTrue(rows)
        for clue in rows:
            self.assertEqual("Z40" in clue, "5,100mAh" in clue)
            self.assertEqual("Z50" in clue, "6,400mAh" in clue)
        self.assertFalse(clues("It has a 5,100mAh battery.", "BATTERY", "noun"))
        self.assertFalse(clues("The 12 Pro has a 5,100mAh battery.", "BATTERY", "noun"))

    def test_service_and_brand(self):
        text = "Google has released the Google Markets app for Android users, adding expense tracking."
        self.assertIn("expense tracking", clues(text, "MARKETS")[0])
        self.assertFalse(clues(text.split(",")[0] + ".", "MARKETS"))
        self.assertIn("Google Markets", clues(text, "APP", "noun")[0])
        text = "On Android, the latest Acme update adds a Location Controls section under Privacy in Settings."
        self.assertEqual(clues(text, "ACME"), ["App with Location Controls under Privacy on Android"])

    def test_capacity_and_language_counts(self):
        text = (
            "Acme's speech mode supports 32 languages, up from 23, and captioning supports 39 languages."
        )
        row = clues(text, "ACME")[0]
        self.assertIn("32 languages in speech mode", row)
        self.assertIn("39 for captioning", row)
        self.assertNotIn("23", row)

    def test_distribution_keeps_tense_and_territorial_scope(self):
        text = "Apple introduced Repair Desk in India through Orion."
        self.assertEqual(
            clues(text, "APPLE"), ["Company that introduced Repair Desk in India through Orion"]
        )
        text = "Sony smart TV owners in 12 countries can play XYZ 8 through Blue Arcade."
        self.assertEqual(
            clues(text, "SONY"), ["Smart TV brand offering XYZ 8 via Blue Arcade in 12 countries"]
        )

    def test_prices_and_tentative_information(self):
        text = "The Samsung Nova 8 starts at Rs. 48,995 for the base model."
        self.assertEqual(clues(text, "SAMSUNG"), ["Brand whose Nova 8 starts at Rs 48,995"])
        for tail in (", a tipster said.", ", an unverified rumour claims.", "?", " if approved."):
            self.assertFalse(clues(text[:-1] + tail, "SAMSUNG"))
        self.assertFalse(clues("Samsung may launch the Nova 8 in Japan.", "JAPAN"))

    def test_proposals_and_plans_remain_tentative(self):
        text = "Apple has proposed an online service called Orchard."
        self.assertEqual(clues(text, "ORCHARD"), ["Apple's proposed online service"])
        self.assertIn("proposing", clues(text, "APPLE")[0])
        text = "SpaceX plans to launch its Raven rocket on Flight 24."
        self.assertIn("plans to launch", clues(text, "RAVEN")[0])
        self.assertIn("planning Flight 24", clues(text, "SPACEX")[0])

    def test_investor_and_investment_direction(self):
        text = "Orchid, a $6 million Rivet investor, responded."
        self.assertEqual(clues(text, "ORCHID"), ["Investor with a $6 million stake in Rivet"])
        self.assertEqual(clues(text, "RIVET"), ["Company with Orchid as a $6 million investor"])
        self.assertFalse(clues("Orchid hopes to invest $6 million in Rivet.", "RIVET"))

    def test_issue_and_debut_prices_are_different(self):
        text = "Juno shares listed at Rs 38.50 on the BSE after an IPO at Rs 34."
        self.assertIn("Rs 38.50", clues(text, "JUNO")[0])
        self.assertNotIn("Rs 34", clues(text, "SHARES", "noun")[0])
        self.assertIn("initials", clues(text, "BSE", "abbreviation")[0])
        self.assertFalse(clues(text, "JUNO", "abbreviation"))

    def test_bill_is_not_an_enacted_law(self):
        text = "A Bill to raise the foreign investment limit in public sector banks from 25% to 40% was listed."
        self.assertIn("Proposed legislation", clues(text, "BILL", "noun")[0])
        self.assertIn("proposed 40%", clues(text, "BANKS", "noun")[0])
        self.assertFalse(clues(text.replace("was listed", "was rejected"), "BILL", "noun"))

    def test_state_and_project_are_distinct(self):
        text = (
            "The Punjab government has approved a six-year, Rs 354.75 crore plan to restore Jaya Fort."
        )
        self.assertEqual(clues(text, "JAYA"), ["Fort in Punjab's Rs 354.75 crore restoration plan"])
        self.assertEqual(clues(text, "PUNJAB"), ["State backing a six-year plan to restore Jaya Fort"])
        self.assertFalse(clues(text.replace("Punjab", "Unknown"), "JAYA"))

    def test_handover_has_one_recipient(self):
        text = "Canada passed the NEXT presidency to Japan on Sunday."
        self.assertIn("from Canada", clues(text, "JAPAN")[0])
        self.assertFalse(clues(text, "CANADA"))
        self.assertIn("in initials", clues(text, "NEXT", "abbreviation")[0])

    def test_host_and_venue(self):
        text = "Bihar will hold the Bird Festival 2030 at Oak Hotel, Patna, on January 14."
        self.assertIn("in Patna", clues(text, "BIHAR")[0])
        self.assertIn("Oak Hotel", clues(text, "PATNA")[0])
        self.assertFalse(clues("Ravi Labs opened in Patna on January 14.", "PATNA"))

    def test_route_direction_and_new_date(self):
        text = "India Air will put its Boeing 737 on Mumbai to Delhi flights from 3 October."
        self.assertIn("from Mumbai", clues(text, "DELHI")[0])
        self.assertIn("to Delhi", clues(text, "MUMBAI")[0])
        text = "Ravi Das's Delhi show was moved from 7 June to 14 June."
        self.assertIn("14 June", clues(text, "DELHI")[0])
        self.assertNotIn("7 June", clues(text, "DELHI")[0])

    def test_ambiguous_or_leaking_definitions_abstain(self):
        text = "Juno listed on the NSE at ₹72. Luna listed on the NSE at ₹72."
        self.assertFalse(clues(text, "JUNO"))
        self.assertFalse(clues(text, "LUNA"))
        self.assertFalse(clues("Debut listed on the NSE at ₹72.", "DEBUT"))


if __name__ == "__main__":
    unittest.main()
