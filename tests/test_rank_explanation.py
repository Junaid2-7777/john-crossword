"""Synthetic projected text only. Include repeated stories and unknown terms."""

import unittest
from copy import deepcopy

from engine import ranking
from news.edition import digest
from solver import reader, referee

FAN = "sports_fan"


def story(title, key="a", body="Tennis practice report.", topic="sports"):
    return {"title": title, "body": body, "id": key, "topic": topic}


def example(articles, clue="Coastal league ___", letter=None, who=FAN):
    slot = {"id": "1A", "row": 1, "col": 1, "direction": "across", "length": 5, "clue": clue}
    board = {"slots": [slot], "mask": [".....", "#.###", "#.###"]}
    attempts = []
    pattern = "....."
    if letter:
        board["slots"].append(
            {"id": "2D", "row": 1, "col": 2, "direction": "down", "length": 3, "clue": "Sound"}
        )
        attempts.append({"word": "2D", "pattern": "...", "guess": letter + "OO", "hit": True})
        pattern = "." + letter + "..."
    view = {**board, "reading": referee._reading(articles, who)}
    move = reader._propose("1A", pattern, reader._rank(reader.index_reading(view["reading"]), clue, 5))
    for key in ("score", "margin"):
        move[key] = round(move[key], 6)
    attempts.append({**move, "hit": False})
    audit = {"view_hash": digest(view), "board_hash": digest(board), "attempts": attempts}
    return view, audit, who, "1A", "2001-01-02", articles


class RankingTests(unittest.TestCase):
    def test_threshold_score_equals_coverage_proximity_title_and_capital(self):
        result = ranking.explain(*example([story("Coastal league Orion")], clue="Coastal league"))
        top = result["candidates"][0]
        self.assertEqual(top["word"], "ORION")
        self.assertEqual(top["score"], 1.0)
        self.assertEqual(top["nearby"], ["coastal", "league"])
        self.assertEqual(
            top["contributions"], {"coverage": 0.6, "proximity": 0.25, "headline": 0.05, "capital": 0.1}
        )
        self.assertEqual(result["units"], 2)
        self.assertTrue(all(row["frequency"] == 1 for row in result["terms"]))

    def test_hidden_text_cannot_supply_a_candidate_or_article_offset(self):
        articles = [story("Coastal league Orion", body="Coastal league Atlas.", topic="other")]
        result = ranking.explain(*example(articles))
        self.assertEqual(result["units"], 1)
        self.assertEqual(result["ranked"], 1)
        self.assertEqual(result["candidates"][0]["word"], "ORION")
        self.assertIn("___", {r["term"] for r in result["terms"] if r["frequency"] == 0})
        with self.assertRaisesRegex(ValueError, "original reader view"):
            ranking.explain(*example(articles)[:-1], [*articles, story("Another story", "b")])

    def test_repeated_projected_headline_lists_every_possible_source(self):
        text = "Coastal league Orion"
        books = [story(text, "b", "Unseen.", "other"), story(text, "a", "Different story.", "other")]
        result = ranking.explain(*example(books))
        self.assertEqual([s["id"] for s in result["candidates"][0]["sources"]], ["a", "b"])
        self.assertEqual(result["units"], 2)

    def test_wrong_crossing_eliminates_original_leader_and_counts_all_exclusions(self):
        books = [story("Coastal league Atlas", "a"), story("Coastal Orion", "b")]
        result = ranking.explain(*example(books, letter="R"))
        self.assertEqual(result["ranked"], 2)
        self.assertEqual(result["compatible"], 1)
        self.assertEqual(result["pattern"], ".R...")
        self.assertEqual(result["candidates"][0]["rank"], 2)
        self.assertEqual(result["excluded"][0]["word"], "ATLAS")
        self.assertEqual(result["excluded"][0]["conflicts"], [2])
        none = ranking.explain(*example(books, letter="X"))
        self.assertEqual(none["candidates"], [])
        self.assertEqual(len(none["excluded"]), 2)

    def test_body_offset_survives_unicode_and_repeated_sentence(self):
        unmatched = "It opened. \n    "
        line = "🎾 " + "very " * 24 + "Coastal league Orion " + "very " * 25 + "late."
        body = unmatched + line + "\n" + line
        books = [story("Fixture", body=body)]
        top = ranking.explain(*example(books))["candidates"][0]
        self.assertEqual(top["field"], "body")
        span = top["sources"][0]["span"]
        self.assertEqual(span["start"], body.index("Orion") - 72)
        self.assertEqual(body[span["start"] : span["end"]], top["excerpt"])
        self.assertEqual(len(top["excerpt"]), 144)
        self.assertEqual(top["contributions"]["headline"], 0.0)

    def test_tampered_scores_crossings_or_sources_never_receive_an_explanation(self):
        args = example([story("Coastal league Orion")])
        for key, change in (("score", -1), ("pattern", "X...."), ("evidence", "different")):
            copy = deepcopy(args)
            copy[1]["attempts"][0][key] = change
            with self.subTest(key=key), self.assertRaises(ValueError):
                ranking.explain(*copy)
        for field in ("board_hash", "view_hash"):
            copy = deepcopy(args)
            copy[1][field] = "0" * 64
            with self.subTest(field=field), self.assertRaises(ValueError):
                ranking.explain(*copy)
        args[1]["attempts"] = []
        with self.assertRaises(LookupError):
            ranking.explain(*args)

    def test_zero_shared_words_and_full_crossings(self):
        args = example([story("Nothing related")], clue="The and")
        data = ranking.explain(*args)
        self.assertEqual(data["terms"], [])
        self.assertEqual(data["ranked"], 0)
        self.assertFalse(data["candidates"])
        view, audit = args[:2]
        view["slots"].append({**view["slots"][0], "id": "1D"})
        audit["attempts"] = [
            {"word": "1D", "guess": "ABCDE", "hit": True, "pattern": "....."},
            {"word": "1A", "pattern": "ABCDE"},
        ]
        audit["view_hash"] = digest(view)
        audit["board_hash"] = digest({k: v for k, v in view.items() if k != "reading"})
        with self.assertRaisesRegex(LookupError, "crossings alone"):
            ranking.explain(*args)


if __name__ == "__main__":
    unittest.main()
