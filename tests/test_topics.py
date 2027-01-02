"""Synthetic regressions for the decision that controls reader access."""

import unittest

from news.topics import topic
from solver.referee import PERSONAS, project
from tests.fixtures.puzzles import fixture


class TopicTests(unittest.TestCase):
    def test_credits_do_not_grant_specialist_access(self):
        for section, outlet in (
            ("Business", "The Economic Times"),
            ("Business", "ABC Profit"),
            ("Tech", "XYZ Tech"),
            ("World Sport", "ABC Sports"),
            ("India Sport", "Sports Now"),
            ("Entertainment", "Business Standard"),
        ):
            with self.subTest(outlet=outlet):
                result = topic(
                    "Local gardens reopen", f"{outlet} reported the gates were open.", section
                )
                self.assertEqual(result, ("other", []))

    def test_credits_survive_in_authorized_reading(self):
        title = "New wearable screen unveiled"
        body = "ABC Sports reported a wearable launch on Tuesday."
        subject, cues = topic(title, body, "India Sport")
        self.assertEqual((subject, cues), ("current_affairs", ["wearable"]))
        puzzle, _ = fixture()
        article = {"title": title, "body": body, "topic": subject}
        for who in PERSONAS:
            expected = {"title": title}
            if who == "current_affairs_fan":
                expected["body"] = body
            self.assertEqual(project(puzzle, [article], who)["reading"], [expected])

    def test_ambiguous_words_require_context(self):
        for title, section in (
            ("A train coach leaves tracks", "India"),
            ("Local club sets goals", "India"),
            ("Resident shares photos of a garden", "Business"),
            ("A new director opens library", "India"),
        ):
            with self.subTest(title=title):
                self.assertEqual(topic(title, title + ".", section), ("other", []))
        self.assertEqual(
            topic("Clubs seek coach", "New football season begins.", "Business")[0], "sports"
        )
        self.assertEqual(
            topic("Festival director speaks", "A new film screens at noon.", "India")[0], "entertainment"
        )
        self.assertEqual(
            topic("Shares rebound", "Shares rose on strong bank earnings.", "Business")[0],
            "current_affairs",
        )

    def test_production_beats_incidental_finance_on_entertainment_desk(self):
        lead = "ABC Profit reports that a concert clashes with a summit."
        subject, cues = topic(
            "New date for the show",
            lead.ljust(360) + "Trade groups and the local government are arranging venues.",
            "Entertainment",
        )
        self.assertEqual(subject, "entertainment")
        self.assertIn("concert", cues)
        self.assertNotIn("profit", cues)
        self.assertEqual(
            topic(
                "Earnings rise", "The film had a strong opening. Its lead actor won.", "Entertainment"
            )[0],
            "entertainment",
        )
        self.assertEqual(
            topic("Studio buys stake in bank", "A company announced a film deal.", "Entertainment")[0],
            "current_affairs",
        )

    def test_sports_coverage_beyond_cricket_and_football(self):
        for title in (
            "Archery gold for mixed team",
            "UFC event postponed",
            "WNBA roster announced",
            "Swimmer wins marathon",
        ):
            with self.subTest(title=title):
                self.assertEqual(topic(title, title + ".", "India")[0], "sports")

    def test_specialist_access_needs_the_right_meaning(self):
        cases = (
            (
                "A league elects its chair",
                "The party's youth wing named its president at a league meeting.",
                "India",
                "current_affairs",
            ),
            ("A debate spanning a century", "The club has met for a century.", "World", "other"),
            ("Teacher shares a practical guide", "She shares tips on opening day.", "India", "other"),
            ("Trade routes in the middle ages", "Two trade routes crossed the hills.", "World", "other"),
            (
                "Two creators trade insults",
                "One Twitch streamer spoke during the stream.",
                "India Sport",
                "entertainment",
            ),
            ("A camera trap at the reserve", "The camera recorded a cat.", "India", "other"),
            ("Swimming pools shut", "No mains water for swimming pools.", "India", "other"),
            (
                "Host recalls a visit from Dhoni",
                "The host told the contestant about Dhoni in this episode.",
                "Entertainment",
                "entertainment",
            ),
            (
                "Club hires new offensive coordinator",
                "A hire after a late touchdown.",
                "World Sport",
                "sports",
            ),
        )
        for title, body, desk, expected in cases:
            with self.subTest(title=title):
                label = topic(title, body, desk)[0]
                self.assertEqual(label, expected)
                puzzle, _ = fixture()
                article = {"title": title, "body": body, "topic": label}
                for who in PERSONAS:
                    reading = project(puzzle, [article], who)["reading"][0]
                    self.assertEqual("body" in reading, who == expected + "_fan")

    def test_corroborated_senses_keep_specialist_access(self):
        cases = (
            ("League fixtures announced", "The club released its league fixtures.", "sports"),
            ("Another unbeaten century", "An unbeaten century at the crease.", "sports"),
            ("Swimming at the Olympics", "The swimming pool hosted two events.", "sports"),
            ("Formula E opens racing season", "A new racing season for Formula E.", "sports"),
            ("Unions approve trade agreement", "The deal will reshape trade.", "current_affairs"),
            ("Shares fall after dividend cut", "The shares fell again.", "current_affairs"),
            ("A compact camera for travel", "The camera starts at a lower price.", "current_affairs"),
        )
        for title, body, expected in cases:
            with self.subTest(title=title):
                self.assertEqual(topic(title, body, "World")[0], expected)

    def test_thin_section_evidence_needs_corroboration(self):
        self.assertEqual(
            topic("Visitors return", "The local park reopens.", "Entertainment"), ("other", [])
        )
        self.assertEqual(
            topic("Visitors return", "The local park reopens.", "India Sport"), ("other", [])
        )
        self.assertEqual(
            topic("Home crowd celebrates", "A late win.", "World Sport"), ("sports", ["win"])
        )
        self.assertEqual(topic("Home crowd celebrates", "A late win.", "India"), ("other", []))
        self.assertEqual(
            topic("Streamer returns", "XYZ Sports reported a comeback.", "India Sport"),
            ("entertainment", ["streamer"]),
        )
        # Equal headline and report support on an unrelated desk stays uncertain.
        self.assertEqual(topic("Cricket and film", "Cricket and film.", "India"), ("other", []))


if __name__ == "__main__":
    unittest.main()
