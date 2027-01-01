"""Fictional reports for the venue and event writer."""

import re
import unittest
from collections import Counter

from creator import terms, venues


def clues(text, answer, topic="sports", kind="name", title=""):
    story = {"title": title, "body": text, "topic": topic}
    return [d["clue"] for d in venues.propose(story, {"answer": answer, "kind": kind})]


class VenuesTest(unittest.TestCase):
    def test_evidence_and_entry_contract(self):
        sentence = "The Pacific Cup will be held at Riverside Grounds in Lisbon on Tuesday."
        article = {
            "topic": "sports",
            "id": "sample",
            "title": "Pacific Cup goes to Lisbon",
            "body": f"Preparations began last month.\n{sentence} Lisbon is ready.",
            "citations": [],
        }
        entry = next(e for e in terms.options(article, Counter()) if e["answer"] == "LISBON")
        draft = venues.propose(article, entry)[0]
        self.assertEqual(set(draft), {"rule", "clue", "evidence", "quality"})
        self.assertEqual(draft["evidence"], sentence)
        self.assertTrue(0 <= draft["quality"] <= 1)
        self.assertTrue(4 <= len(draft["clue"].split()) <= 14)
        self.assertNotIn(entry["answer"], re.sub("[^A-Z]", "", draft["clue"].upper()))
        draft.clear()
        self.assertTrue(venues.propose(article, entry)[0])
        self.assertFalse(clues(sentence, "LISBON", "other"))
        self.assertFalse(clues(sentence, "LISBON", kind="abbreviation"))

    def test_signatories_need_the_same_document_and_subject(self):
        text = (
            "Finance minister Ravi Nair and US Trade Representative Clare Cole signed a note "
            "in Lisbon declaring the substantial conclusion of trade talks."
        )
        self.assertEqual(
            clues(text, "LISBON", "current_affairs"),
            ["Where Nair and Cole signed a note on trade talks"],
        )
        for other in ("will sign", "reportedly signed", "denied that they signed"):
            self.assertFalse(clues(text.replace("signed", other), "LISBON", "current_affairs"))
        self.assertFalse(
            clues(text.replace(" in Lisbon", ". Talks in Lisbon"), "LISBON", "current_affairs")
        )

    def test_statement_does_not_imply_a_signed_treaty(self):
        text = "Spain and Nepal signed a joint statement on June 12, 2029 ending EFTA negotiations."
        self.assertEqual(
            clues(text, "NEPAL", "current_affairs"),
            ["Spain's partner in the June 12 statement ending EFTA talks"],
        )
        self.assertFalse(clues(text.replace("Spain", "Allen"), "NEPAL", "current_affairs"))

    def test_meeting_distinguishes_hosts_guests_and_venue(self):
        text = "NCL officials met CPL team captains and state associations in Dubai."
        self.assertEqual(clues(text, "DUBAI"), ["Where NCL officials met CPL team captains"])
        self.assertEqual(
            clues(text, "NCL", kind="abbreviation"),
            ["Body whose officials met CPL team captains in Dubai, in initials"],
        )
        self.assertFalse(clues(text, "CPL", kind="abbreviation"))
        self.assertFalse(clues(text.replace("Dubai", "December"), "NCL", kind="abbreviation"))

    def test_official_meetings_and_chair_transfer(self):
        text = "The Vienna G15 summit produced the Park Declaration."
        self.assertEqual(
            clues(text, "VIENNA", "current_affairs"),
            ["Site of the G15 summit that produced the Park Declaration"],
        )
        text = "Nepal handed the ABC chair to Spain at the end of a three-day Rome meeting."
        self.assertEqual(
            clues(text, "ROME", "current_affairs"), ["City of the ABC handover from Nepal to Spain"]
        )
        self.assertFalse(clues(text, "SPAIN", "current_affairs"))

    def test_plans_and_requests_are_not_completed_projects(self):
        text = "Works Minister K. Ravi Shah asked officials to expedite the Vista Rail Project."
        self.assertEqual(
            clues(text, "VISTA", "current_affairs"), ["Rail project K. Ravi Shah wants expedited"]
        )
        text = (
            "The University of Avalon Haven received a letter of intent from "
            "India's Research Council for a Pune campus."
        )
        self.assertEqual(
            clues(text, "HAVEN", "current_affairs"),
            ["University of Avalon campus named in plans for Pune"],
        )
        self.assertFalse(clues(text, "PUNE", "current_affairs"))

    def test_auction_status_and_count(self):
        text = "Six NCL teams are in Goa for the 2030 mini-auction."
        self.assertEqual(clues(text, "GOA"), ["Where six NCL teams gathered for the 2030 mini-auction"])
        self.assertEqual(clues(text, "GOA"), clues(text + " Jamie moved to Milan.", "GOA"))
        self.assertFalse(clues(text.replace("are in", "are not in"), "GOA"))
        done = "The National Cup League (NCL) 2030 draft was held in Dubai."
        self.assertEqual(clues(done, "DUBAI"), ["City where the 2030 NCL draft took place"])
        self.assertFalse(clues(done.replace("was held", "could be held"), "DUBAI"))
        text = "The board added three Nepal players to the NCL 2029 auction shortlist."
        self.assertEqual(
            clues(text, "AUCTION", kind="noun"),
            ["NCL 2029 bidding event whose shortlist gained three Nepal players"],
        )

    def test_series_stage_sides_and_rain(self):
        text = "Canada lead Nepal 1-0 in the three-match ODI series and play the second game in Goa."
        self.assertEqual(clues(text, "GOA"), ["Venue for the second ODI between Canada and Nepal"])
        text = "Canada and Nepal are level at 1-1 before the third and final Test in Goa."
        self.assertEqual(
            clues(text, "GOA"), ["Venue for the third and final Test between Canada and Nepal"]
        )
        text = "Rain halted the first T20I in Goa with Nepal at 76 for 3 and Canada 51 for 2."
        self.assertEqual(
            clues(text, "GOA"), ["Rain-hit venue for the first T20I between Nepal and Canada"]
        )
        self.assertFalse(clues(text.replace("Canada 51", "51"), "GOA"))

    def test_home_ground_and_alias(self):
        text = "Haven is NCL’s home ground. Play resumed at Haven, the Riverside Stadium in London."
        self.assertEqual(
            clues(text, "HAVEN"), ["Another name for London's Riverside Stadium", "Home ground of NCL"]
        )
        self.assertEqual(
            clues(text, "NCL", kind="abbreviation"), ["Team with Haven as its home ground, in initials"]
        )

    def test_conflicting_or_leaking_venues(self):
        text = "The Pacific Cup was held in Lisbon."
        ambiguous = text + " " + text.replace("Lisbon", "Rome")
        for name in ("LISBON", "ROME"):
            self.assertFalse(clues(ambiguous, name))
        self.assertFalse(clues(text.replace("Pacific", "Lisbon"), "LISBON"))
        self.assertFalse(clues(text.replace("Lisbon", "New York"), "NEW"))
        self.assertEqual(clues(text, "LISBON"), clues(text + " " + text, "LISBON", title=text))

    def test_host_tense_and_competition(self):
        for tense, verb in (
            ("will be", "set to host"),
            ("are being", "hosting"),
            ("were", "that hosted"),
        ):
            text = f"The Coastal Games {tense} held in Goa."
            self.assertEqual(clues(text, "GOA"), [f"State {verb} the Coastal Games"])
        text = "The tennis competitions of the 3rd Coastal Games began at Bay Arena in Kochi."
        self.assertEqual(clues(text, "KOCHI"), ["Site of Coastal Games tennis at Bay Arena"])

    def test_schedule_contradictions_anywhere_in_article(self):
        text = "The next NCL final is scheduled for Kochi on 22 April 2029."
        self.assertEqual(clues(text, "KOCHI"), ["Scheduled venue for the NCL final on 22 April 2029"])
        for issue in ("Final postponed", "Final moved to London", "Event called off", "Venue changed"):
            self.assertFalse(clues(text, "KOCHI", title=issue))
            self.assertFalse(clues(text + " " + issue + ".", "KOCHI"))

    def test_race_result_and_year(self):
        text = "The filly Aurora, ridden by Sid H, won the Hill Oaks (Gr. 2) in London on 22 April 2029."
        self.assertEqual(clues(text, "AURORA"), ["Winner of the 2029 Hill Oaks in London"])
        self.assertEqual(clues(text, "LONDON"), ["City where Aurora won the Hill Oaks"])
        self.assertFalse(clues(text.replace("won", "could win"), "AURORA"))

    def test_concert_move_and_award_initials(self):
        text = "Meera Shah's Pune concert has been moved from 7 April to 15 April."
        self.assertEqual(
            clues(text, "PUNE", "entertainment"),
            ["City where Meera Shah's concert moved from 7 April to 15 April"],
        )
        text = "The PAA Awards are organised by the Pune Arts Academy."
        self.assertEqual(
            clues(text, "AWARDS", "entertainment", "noun"), ["Honours from the Pune Arts Academy"]
        )
        self.assertFalse(clues(text.replace("PAA", "AAA"), "AWARDS", "entertainment", "noun"))
