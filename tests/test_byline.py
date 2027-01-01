"""Synthetic index and article pairs for single-digit publication dates."""

import unittest

from news import acquire, edition

DAY = "2025-01-02"
TITLE = "City library opens a reading room"
URL = "https://allindia.news/news/library-opening/"
INDEX = f"- [{TITLE}]({URL}index.md): Library news. (India, 02 January 2025, 09:45 IST)"
ARTICLE = f"""---
canonical: "{URL}"
url: "{URL}index.md"
site: "AllIndia.news"
language: "en-IN"
published: "{DAY}T04:15:30+00:00"
updated: "{DAY}T10:00:00+05:30"
---
# {TITLE}
_Local readers visited the new room._

Published 02 January 2025, 09:45 IST by AllIndia.news.

## Regular mode
{"Residents brought books for the new library shelves. " * 9}

## Sources
1. [Library](https://example.org/library)
"""


class BylineTests(unittest.TestCase):
    def setUp(self):
        self.row = acquire.parse_index(INDEX, DAY)[0]

    def test_padding_in_either_place_yields_the_same_article(self):
        plain = ARTICLE.replace("02 January", "2 January")
        expected = edition.article(plain, DAY, self.row)
        for label in ("02 January", "2 January"):
            row = acquire.parse_index(INDEX.replace("02 January", label), DAY)[0]
            self.assertEqual(edition.article(ARTICLE, DAY, row), expected)
            self.assertEqual(edition.article(plain, DAY, row), expected)

    def test_byline_must_match_except_for_one_leading_zero(self):
        for original, replacement in (
            ("02 January", "002 January"),
            ("02 January", "03 January"),
            ("02 January", "02 February"),
            ("02 January 2025", "02 January 2024"),
            ("09:45 IST", "09:46 IST"),
            ("09:45 IST", "9:45 IST"),
            ("09:45 IST", "09:45 UTC"),
            ("by AllIndia.news.", "by Other News."),
        ):
            with self.subTest(replacement=replacement), self.assertRaisesRegex(ValueError, "byline"):
                edition.article(ARTICLE.replace(original, replacement), DAY, self.row)

    def test_two_digit_day_cannot_gain_a_zero(self):
        day = "2025-01-12"
        story = ARTICLE.replace(DAY, day).replace("02 January", "12 January")
        row = acquire.parse_index(INDEX.replace("02 January", "12 January"), day)[0]
        self.assertEqual(edition.article(story, day, row)["published_date"], day)
        with self.assertRaisesRegex(ValueError, "byline"):
            edition.article(story.replace("12 January", "012 January"), day, row)

    def test_metadata_still_requires_the_edition_day_and_publication_minute(self):
        for original, replacement, reason in (
            (f"{DAY}T04:15", "2025-01-01T04:15", "date"),
            (f"{DAY}T10:00", "2025-01-03T10:00", "date"),
            ("10:00:00+05:30", "22:00:00+00:00", "date"),
            ("04:15:30+00:00", "04:15:30", "date"),
            ("04:15:30", "04:16:30", "byline"),
        ):
            with self.subTest(replacement=replacement), self.assertRaisesRegex(ValueError, reason):
                edition.article(ARTICLE.replace(original, replacement), DAY, self.row)

    def test_index_date_time_title_and_link_must_match(self):
        with self.assertRaisesRegex(ValueError, "No dated"):
            acquire.parse_index(INDEX.replace("02 January", "03 January"), DAY)
        for key, replacement, reason in (
            ("time", "09:46", "byline"),
            ("title", TITLE + " today", "title"),
            ("link", "/news/another-library/", "origin"),
        ):
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, reason):
                edition.article(ARTICLE, DAY, {**self.row, key: replacement})
