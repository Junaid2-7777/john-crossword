"""Check that result clues describe the right fixture using only their cited sentence."""

import unittest

from creator.patterns import propose


def results(body, answer, title=""):
    article = {"topic": "sports", "title": title, "body": body}
    drafts = propose(article, {"answer": answer, "kind": "name"})
    return [
        (draft["clue"], draft["evidence"])
        for draft in drafts
        if draft["rule"] in {"sports_result", "run_margin"}
    ]


class SportsContextTest(unittest.TestCase):
    def test_competition_keeps_margin_and_direction(self):
        for tail in (
            "in a River Valley Trophy Elite Group B match in London",
            "under the DLS method in a River Valley Trophy Group B match",
            "in a Group B match of the River Valley Trophy",
            "in their River Valley Trophy match",
        ):
            with self.subTest(tail=tail):
                story = f"Spain beat France by 17 runs {tail}."
                for answer, base in (
                    ("SPAIN", "Side that beat France by 17 runs"),
                    ("FRANCE", "Side that lost to Spain by 17 runs"),
                    ("RUNS", "Spain beat France by 17 of these"),
                ):
                    self.assertEqual(
                        results(story, answer), [(f"{base} in the River Valley Trophy", story)]
                    )

    def test_ground_and_phase_stay_with_their_result(self):
        story = (
            "Spain beat France 3-1 at the River Stadium, while Canada beat Italy 4-0 "
            "to finish the Coast League group stage unbeaten."
        )
        for answer, clue in (
            ("SPAIN", "Side that beat France 3-1 at the River Stadium"),
            ("FRANCE", "Side that was beaten 3-1 by Spain at the River Stadium"),
            ("CANADA", "Side that beat Italy 4-0 in the Coast League"),
        ):
            self.assertEqual(results(story, answer), [(clue, story)])

    def test_gender_and_stage_are_preserved(self):
        for phrase, expected in (
            ("women’s basketball final at the City Arena", "women’s basketball final"),
            ("men's semi-final of the World team squash championships", "men's team squash semi-final"),
            ("River Cup qualifier", "River Cup qualifier"),
        ):
            with self.subTest(phrase=phrase):
                story = f"Spain beat Canada 3-1 in the {phrase}."
                self.assertEqual(
                    results(story, "SPAIN"), [(f"Side that beat Canada 3-1 in the {expected}", story)]
                )

    def test_cricket_format_and_final(self):
        for tail, expected in (
            ("in the first women's ODI in London", "first women's ODI"),
            ("in second T20I", "second T20I"),
            ("to level the Test series", "Test series"),
        ):
            with self.subTest(tail=tail):
                story = f"Spain beat France by 20 runs {tail}."
                self.assertEqual(
                    results(story, "RUNS"),
                    [(f"Spain beat France by 20 of these in the {expected}", story)],
                )
        final = "Spain beat France by 20 runs in the River Cup final."
        self.assertEqual(
            results(final, "RUNS"), [("Spain won the River Cup final by 20 of these", final)]
        )

    def test_headline_and_body_remain_independent(self):
        title = "Spain beat France by one run as Ford hits 109"
        body = "Spain beat France by one run in the River Cup."
        self.assertCountEqual(
            results(body, "FRANCE", title),
            [
                ("Side that lost to Spain by one run as Ford scored 109", title),
                ("Side that lost to Spain by one run in the River Cup", body),
            ],
        )

    def test_unsupported_tails_leave_the_original_clue(self):
        for tail in (
            "to reach the River Cup final",
            "in the River Cup qualifying campaign",
            "in the River Cup warm-up",
            "at the River Stadium training ground",
            "as Ford hit 109 sixes",
            "on Monday. The next game is at the River Stadium",
        ):
            with self.subTest(tail=tail):
                story = f"Spain beat France by 17 runs {tail}."
                evidence = story.partition(".")[0] + "."
                self.assertEqual(
                    results(story, "SPAIN"), [("Side that beat France by 17 runs", evidence)]
                )

    def test_no_cricket_inference_from_a_scoreline(self):
        for tail in ("as Ford hits 109", "in the second Test", "to level the ODI series"):
            story = f"Spain beat France 4-2 {tail}."
            self.assertEqual(results(story, "SPAIN"), [("Side that beat France 4-2", story)])

    def test_leak_or_excess_length_falls_back_for_that_answer_only(self):
        story = "Spain beat France 4-2 at the Spain Arena."
        self.assertEqual(results(story, "SPAIN"), [("Side that beat France 4-2", story)])
        self.assertEqual(
            results(story, "FRANCE"), [("Side that was beaten 4-2 by Spain at the Spain Arena", story)]
        )
        story = "Spain beat South Africa by 17 runs in the U-21 Women's River Valley Cup final."
        self.assertEqual(results(story, "SPAIN"), [("Side that beat South Africa by 17 runs", story)])
