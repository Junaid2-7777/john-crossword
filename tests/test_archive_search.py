"""Cross-edition search must preserve dates, Unicode source ranges and run boundaries."""

from __future__ import annotations

import unittest
from types import SimpleNamespace
from unittest.mock import Mock

from engine.archive_search import Search

DAYS = ("2026-12-14", "2026-12-11", "2026-12-12")


def edition(day):
    articles, answers = {}, {}
    summary = {"date": day, "digest": day + "text", "bank_digest": day + "bank"}
    for key, topic, title in (
        ("1", "sports", "Final score"),
        ("2", "current_affairs", "Straße news"),
        ("3", "other", "Local weather"),
    ):
        articles[key] = {
            "id": key,
            "topic": topic,
            "title": title,
            "body": f"🎯 Die Straße near the old museum on {day}." + (" More." * 45),
            "published_at": day + "T0" + key + ":00:00+05:30",
            "section": "Test",
            "citations": [],
        }
    for key, answer in (("1", "GOAL"), ("2", "HALL")):
        answers[answer] = {
            "article_id": key,
            "answer": answer,
            "topic": articles[key]["topic"],
            "variants": [{"clue": "First museum"}, {"clue": "Second museum"}],
        }
    return SimpleNamespace(
        articles=articles, answers=answers, by_story={}, titles=["3", "2", "1"], summary=summary
    )


class SearchTests(unittest.TestCase):
    def setUp(self):
        self.read = Mock(side_effect=edition)
        self.index = Search(self.read)

    def test_literal_query_returns_original_span_even_when_casefold_expands_a_character(self):
        first, second, third = self.index.query(DAYS, term="  STRASSE ", limit=3)["items"]
        self.assertEqual(second["match"], {"field": "title", "start": 0, "end": 6})
        self.assertEqual(first["match"], third["match"])
        self.assertNotIn("snippet", second)
        self.assertTrue(first["snippet"].endswith("…"))
        text = edition(first["date"]).articles["3"]["body"]
        for term in ("strasse", "SSE", "museum", "🎯", "more."):
            row = self.index.query(DAYS, term=term, topic="other")["items"][0]
            span = row["match"]
            matched = text[span["start"] : span["end"]]
            self.assertEqual(matched.casefold(), term.casefold())
            self.assertIn(matched, row["snippet"])
        self.assertEqual(self.index.query(DAYS, term=".*")["total"], 0)
        self.assertEqual(self.read.call_count, 3)

    def test_topics_count_before_filter_and_dates_after_on_all_pages(self):
        result = self.index.query(DAYS, term="museum", topic="sports", offset=1, limit=1)
        self.assertEqual(result["total"], 3)
        self.assertEqual(sum(result["counts"].values()), 9)
        self.assertEqual(result["dates"], dict.fromkeys(DAYS, 1))
        self.assertEqual(result["items"][0]["date"], "2026-12-12")
        result = self.index.query(DAYS, term="2026-12-11", offset=100)
        self.assertEqual(result["items"], [])
        self.assertEqual(result["dates"], {"2026-12-14": 0, "2026-12-11": 3, "2026-12-12": 0})
        self.assertEqual(self.index.query(DAYS, mode="words", term="museum")["total"], 6)
        self.assertEqual(self.index.query(DAYS, mode="words", term="goal")["total"], 3)

    def test_only_recorded_dates_and_stories_contribute_to_results_or_counts(self):
        day = DAYS[-1]
        meta = {
            "date": day,
            "edition_digest": day + "text",
            "bank_digest": day + "bank",
            "article_ids": ["2"],
        }
        for mode in ("reports", "words"):
            result = self.index.query(DAYS, mode=mode, manifests={day: meta})
            self.assertEqual(result["total"], 1)
            self.assertEqual(result["dates"], {day: 1})
            self.assertEqual(sum(result["counts"].values()), 1)
            self.assertEqual(result["items"][0]["topic"], "current_affairs")
        self.read.assert_called_once_with(day)
        for key, value in (
            ("date", DAYS[0]),
            ("edition_digest", "other"),
            ("bank_digest", "other"),
            ("article_ids", ["1", "1"]),
            ("article_ids", ["absent"]),
        ):
            with self.subTest(key=key), self.assertRaises(ValueError):
                self.index.query(DAYS, manifests={day: {**meta, key: value}})
        for manifests in ({}, {day: None}, {"other": meta}):
            with self.assertRaises(ValueError):
                self.index.query(DAYS, manifests=manifests)

    def test_invalid_filters_do_not_open_any_editions(self):
        for options in (
            {"mode": "hidden"},
            {"topic": "unknown"},
            {"limit": 0},
            {"offset": -1},
            {"term": "a" * 121},
            {"limit": 101},
        ):
            with self.subTest(options), self.assertRaises(ValueError):
                self.index.query(DAYS, **options)
        self.read.assert_not_called()
