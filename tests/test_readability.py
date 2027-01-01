"""Printing and evidence checks for the second editorial pass, with synthetic prose."""

import unittest

from creator import bank, brieffacts, commerce, patterns, phrases, venues
from tests.test_wording import sentence


def _clues(module, answer, title, body="", topic="current_affairs", kind="name"):
    article = {"title": title, "body": body, "topic": topic}
    entry = {"answer": answer.upper(), "kind": kind}
    drafts = module.propose(article, entry)
    return [bank._variant(article, entry, draft)["clue"] for draft in drafts]


class ReadabilityTest(unittest.TestCase):
    def test_proposed_limit_is_still_proposed_and_units_are_exact(self):
        title = "CBR Proposes Higher Rs 40 Lakh Limit for Special Credit Label"
        body = "A higher limit of Rs 40 lakh could secure the special credit status."
        self.assertEqual(
            _clues(commerce, "CBR", title, body, kind="abbreviation"),
            ["Group proposing a higher Rs 40 lakh limit for the special credit label (abbr.)"],
        )
        self.assertFalse(_clues(commerce, "CBR", title.replace("Proposes", "Approves"), body))

    def test_preserve_acronyms_and_titles(self):
        self.assertEqual(
            _clues(commerce, "FCC", "FCC Proposes Easier Rules for KYC at Green Bank"),
            ["Group proposing easier rules for KYC at Green Bank (abbr.)"],
        )
        self.assertEqual(
            _clues(commerce, "FCC", "FCC Proposes New Horizon Fund for Schools"),
            ["Group proposing New Horizon Fund for Schools (abbr.)"],
        )

    def test_session_name_has_both_dates_and_the_actual_count(self):
        title = "The Monsoon Session will run from 15 to 20 August with four sittings."
        self.assertEqual(
            _clues(brieffacts, "Monsoon", title),
            ["Season in the name of the 15–20 August session with four sittings"],
        )
        self.assertFalse(_clues(brieffacts, "Monsoon", title.replace("will", "might")))

    def test_rental_and_date_belong_to_this_title(self):
        start = "Midnight: Part Two will be on CloudView"
        self.assertIn(
            "Word before “Part Two” in a rental on CloudView from January 23",
            _clues(
                patterns,
                "Midnight",
                start + " from January 23 as a rental title.",
                topic="entertainment",
            ),
        )
        other = start + " while Blue Mountain will be on StarView as a rental title."
        self.assertEqual(
            _clues(patterns, "Midnight", other, topic="entertainment"),
            ["Word before “Part Two” in a title on CloudView"],
        )
        directed = "Midnight: Part Two, directed by Devin King, opened on Sunday."
        self.assertIn(
            "Word before “Part Two” in the title directed by Devin King",
            _clues(patterns, "Midnight", directed, topic="entertainment"),
        )

    def test_childhood_cannot_be_inferred_from_visits_or_a_partial_place(self):
        text = "Alice Allen grew up near Silver Creek, Oregon, and now lives in Iowa."
        self.assertIn(
            "Where Alice Allen grew up near Silver Creek",
            _clues(venues, "Oregon", text, topic="sports"),
        )
        for change in (
            "Alice Allen played near Silver Creek, Oregon.",
            "Alice Allen grew up in Fairfax, West Virginia.",
            "Alice Allen grew up near Heights, Oregon City.",
            "Alice Allen grew up near Silver Creek, Oregon, a disputed claim.",
        ):
            with self.subTest(text=change):
                for answer in ("Oregon", "West"):
                    self.assertFalse(_clues(venues, answer, change, topic="sports"))

    def test_a_mount_mistagged_as_a_person(self):
        row = sentence("Spring Violet won the Coast Open", subject=1, people=(0, 1), lemma="win")
        report = "Spring Violet, ridden by Anil, won by two lengths."
        art = {"title": "Spring Violet wins", "body": report + " The horse was fast.", "topic": "sports"}
        self.assertEqual(phrases.name_links([row], "sports")["SPRING"], "Violet")
        results = phrases.proposals(art, [row])
        for word, expected in (("SPRING", "Before Violet"), ("VIOLET", "After Spring")):
            self.assertEqual(len(results[word]), 1)
            item = results[word][0]
            self.assertEqual(item["rule"], "mount")
            self.assertEqual(item["evidence"], report)
            self.assertEqual(item["clue"], expected + " in the name of the horse Anil rode")
            bank._variant(art, {"answer": word}, item)

    def test_named_campaign_does_not_become_an_accomplishment(self):
        title = "Assam plans New Rivers campaign to clean local lakes"
        self.assertIn(
            "State planning the New Rivers campaign to clean local lakes",
            _clues(brieffacts, "Assam", title),
        )
        for other in ("Assam River", "City", "Aurora"):
            self.assertFalse(_clues(brieffacts, other, title.replace("Assam", other)))
        self.assertFalse(_clues(brieffacts, "Assam", title + " after talks"))
        self.assertFalse(_clues(brieffacts, "Assam", "Editorial schedule", title))
        self.assertIn(
            "State set to study a plan for a nature park",
            _clues(brieffacts, "Tripura", "Tripura to study plan for a nature park"),
        )
        title = "Tripura to press for half of new river project funding"
        self.assertIn(
            "State set to press for half of new river project funding",
            _clues(brieffacts, "Tripura", title),
        )

    def test_only_the_cast_named_for_this_title(self):
        line = "Hindi film Twilight, starring Zara Park and Maya Lane as sisters, opens on Friday."
        self.assertIn(
            "Language of the film Twilight, starring Zara Park and Maya Lane",
            _clues(patterns, "Hindi", line, topic="entertainment"),
        )
        other = "Hindi film Twilight opens before Border, starring Zara Park and Maya Lane as sisters."
        self.assertFalse(_clues(patterns, "Hindi", other, topic="entertainment"))
        known = "Zara Park, known for the television show Ocean Blue, will visit Spain."
        self.assertIn(
            "Park known for the television show Ocean Blue",
            _clues(patterns, "Zara", known, topic="entertainment"),
        )
        self.assertFalse(
            _clues(patterns, "Zara", known.replace("known", "not known"), topic="entertainment")
        )

    def test_no_mount_without_an_attested_name_and_rider(self):
        title = "Spring Violet wins"
        for body in (
            "Spring Violet, ridden by Anil, won the race.",
            "A horse called Red Violet, ridden by Anil, won.",
            "Winter Spring Violet, ridden by Anil, beat another horse.",
            "Spring Violet, ridden by Anil, might be the fastest horse.",
            "Spring Violet led a horse past Anil.",
        ):
            with self.subTest(text=body):
                self.assertFalse(
                    phrases.proposals({"title": title, "topic": "sports", "body": body}, [])
                )
