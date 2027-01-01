"""A title belongs to a particular person, employer and point in time."""

import unittest

from tests.test_patterns import clues, drafts


class RoleGuardTest(unittest.TestCase):
    def test_former_covers_both_affiliations_and_the_sport(self):
        text = "West Coast hired former ABC and New Town coach Ravi Ford on Friday."
        self.assertEqual(clues(text, "FORD"), ["Former ABC and New Town coach Ravi"])
        self.assertEqual(
            clues(text, "RAVI"), ["Before Ford in the former ABC and New Town coach's name"]
        )
        self.assertFalse(clues(text, "COACH"))
        text = "Former India cricket captain Ravi Ford spoke."
        self.assertEqual(clues(text, "FORD"), ["Former India cricket captain Ravi"])
        self.assertEqual(
            clues("Ravi Ford, former coach of ABC and New Town, spoke.", "FORD"),
            ["Former ABC and New Town coach Ravi"],
        )

    def test_departure_tense_and_role_objects(self):
        for tail, status in (
            ("has left the company to pursue an opportunity", "Former"),
            ("has left to take an opportunity outside the firm", "Former"),
            ("stepped down as chief executive officer after two years", "Former"),
            ("will step down in June", "Outgoing"),
            ("resigned as CEO on Monday", "Outgoing"),
            ("is leaving the firm", "Departing"),
        ):
            with self.subTest(tail=tail):
                story = f"Aster CEO Ravi Ford {tail}."
                self.assertEqual(clues(story, "FORD"), [f"{status} Aster CEO Ravi"])
                self.assertFalse(clues(story, "ASTER", topic="current_affairs"))
        story = "New Town head coach Ravi Ford leaves club by agreement"
        self.assertEqual(clues(story, "FORD"), ["Departing New Town head coach Ravi"])
        self.assertFalse(clues(story, "COACH"))

    def test_matching_job_only_and_original_evidence(self):
        title = "Aster CEO Ravi Ford speaks"
        for phrase in ("the CEO of Aster", "the Aster chief executive officer"):
            with self.subTest(phrase=phrase):
                text = f"Ravi Ford, {phrase}, has left the company."
                rows = drafts(text, "FORD", title=title)
                self.assertEqual([r["clue"] for r in rows], ["Former Aster CEO Ravi"])
                self.assertEqual(rows[0]["rule"], "apposition")
                self.assertEqual(rows[0]["evidence"], text)
                self.assertFalse(clues(text, "ASTER", topic="current_affairs", title=title))
        text = "Aster chief executive officer Ravi Ford spoke."
        title = "Ravi Ford leaves Aster CEO role"
        self.assertFalse(clues(text, "ASTER", topic="current_affairs", title=title))
        self.assertFalse(clues(text, "FORD", title=title))
        for other in (
            "Nina Shah leaves Aster CEO role",
            "Ravi Ford leaves Meadow CEO role",
            "Ravi Ford leaves Aster chairman role",
        ):
            with self.subTest(other=other):
                self.assertEqual(
                    clues(text, "FORD", title=other), ["Aster chief executive officer Ravi"]
                )

    def test_travel_and_other_people_never_change_the_role(self):
        for tail in (
            "left Miami for Brussels",
            "departed for Japan",
            "left the office to join a meeting",
            "left the field for a scan",
            "left the team hotel",
            "left the club after dinner",
            "quit smoking",
            "said Nina Shah has left the company",
            "resigned from the board",
            "stepped down as chairman",
            "spoke. Meadow CEO Nina Shah resigned",
        ):
            with self.subTest(tail=tail):
                story = f"Aster CEO Ravi Ford {tail}."
                self.assertEqual(clues(story, "FORD"), ["After Ravi in the Aster CEO's name"])
                self.assertIn(
                    "Organisation with Ravi Ford as CEO", clues(story, "ASTER", topic="current_affairs")
                )

    def test_a_retired_player_is_distinct_from_a_retired_innings(self):
        self.assertEqual(
            clues("Canada spinner Ravi Ford ends playing career at 36.", "FORD"),
            ["Retiring Canada spinner Ravi"],
        )
        self.assertEqual(
            clues("Canada batter Ravi Ford has retired from all forms of cricket.", "FORD"),
            ["Retired Canada batter Ravi"],
        )
        self.assertEqual(
            clues("Canada batter Ravi Ford retired hurt during the game.", "FORD"),
            ["After Ravi in the Canada batter's name"],
        )
        self.assertEqual(
            clues("Canada head coach Ravi Ford ends his playing career.", "FORD"),
            ["Canada head coach Ravi"],
        )

    def test_qualified_officials_do_not_license_current_office_clues(self):
        for text, place, clue in (
            ("Italy PM Ravi Ford resigns on Monday.", "ITALY", "Outgoing Italy PM Ravi"),
            (
                "Goa Chief Minister Ravi Ford resigned from office.",
                "GOA",
                "Outgoing Goa chief minister Ravi",
            ),
            ("Aster Interim CEO Ravi Ford spoke.", "ASTER", "Interim Aster CEO Ravi"),
            ("Aster's acting CEO Ravi Ford spoke.", "ASTER", "Acting Aster CEO Ravi"),
            ("Ex-Aster CEO Ravi Ford spoke.", "ASTER", "Former Aster CEO Ravi"),
        ):
            with self.subTest(text=text):
                self.assertEqual(clues(text, "FORD"), [clue])
                self.assertFalse(clues(text, place, topic="current_affairs"))

    def test_appointments_distinguish_old_and_new_offices(self):
        story = "India's parliament chose Agriculture Minister Ravi Ford as vice president on Friday."
        self.assertEqual(clues(story, "FORD"), ["Ravi chosen as vice president by India's parliament"])
        story = "The council appointed former Justice Minister Ravi Ford as director general."
        self.assertEqual(clues(story, "FORD"), ["Former justice minister Ravi"])
        story = "Former Canada PM Nina Shah and Italian PM Ravi Ford met in Rome."
        self.assertEqual(clues(story, "FORD"), ["After Ravi in the Italian PM's name"])

    def test_affiliations_and_sentence_initial_modifiers(self):
        for text, expected in (
            ("Television actor Ravi Ford spoke.", "After Ravi in the television actor's name"),
            ("Film director Ravi Ford spoke.", "After Ravi in the film director's name"),
            ("Royal Television actor Ravi Ford spoke.", "Royal Television actor Ravi"),
            ("Bank of Scotland Governor Ravi Ford spoke.", "Bank of Scotland governor Ravi"),
            ("Commerce and Industry Minister Ravi Ford spoke.", "Commerce and industry minister Ravi"),
            ("West State wide receiver Ravi Ford spoke.", "West State wide receiver Ravi"),
        ):
            with self.subTest(text=text):
                self.assertEqual(clues(text, "FORD"), [expected])
        story = "Punjab Chief Minister Ravi Ford spoke."
        self.assertEqual(
            clues(story, "PUNJAB", title="Punjab in Pakistan holds talks"),
            ["Region with Ravi Ford as chief minister"],
        )
        self.assertEqual(
            clues(story, "PUNJAB", title="Punjab in India holds talks"),
            ["State with Ravi Ford as chief minister"],
        )
