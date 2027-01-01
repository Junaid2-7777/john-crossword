"""Synthetic publication fixtures. No network access or press archive required."""

import gzip
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from news import acquire, edition
from news.topics import deduplicate, topic

DAY = "2026-12-18"
TITLE = "Orbit Ltd hosts local cricket tournament"
URL = "https://allindia.news/news/orbit-sport-day/"
LABEL = "- [{title}]({url}index.md): Orbit news. (Business, 18 December 2026, 16:03 IST)"
ROW = {"link": "/news/orbit-sport-day/", "section": "Business", "time": "16:03", "title": TITLE}
ARTICLE = f"""---
canonical: "{URL}"
url: "{URL}index.md"
site: "AllIndia.news"
language: "en-IN"
published: "{DAY}T16:03:12+05:30"
updated: "{DAY}T17:05:00+05:30"
---

# {TITLE}

_Orbit hosted its first cricket tournament._

Published 18 December 2026, 16:03 IST by AllIndia.news.

## Regular mode

Orbit held a cricket tournament in the town on Friday. The cup went to the travelling players. [1]

The team were wearing their usual summer colours at the start of the match, as the captain waited for a chance to take the first wicket. Two bowlers had already been picked for the tournament. The prizes for batting, bowling and fielding were presented before the crowd left the stadium. [2]

## Student mode
Ignored simplified text.

## Sources
1. [First](https://example.org/a?tracker=12)
2. [Second](https://example.org/b#section)
"""


class NewsTests(unittest.TestCase):
    def test_index_accepts_only_own_dated_links_deduplicated(self):
        line = LABEL.format(title=TITLE, url=URL)
        invalid = [
            line.replace("18 December", "17 December"),
            line.replace("allindia.news", "allindia.news.invalid"),
            line.replace("news/orbit", "news/../orbit"),
            line.replace("news/orbit", "news/2026/orbit"),
        ]
        self.assertEqual(acquire.parse_index("\n".join([line, line, *invalid]), DAY), [ROW])
        with self.assertRaises(ValueError):
            acquire.parse_index("\n".join(invalid), DAY)

    def test_projection_keeps_only_regular_body_and_reference_urls(self):
        a = edition.article(ARTICLE, DAY, ROW)
        self.assertEqual(a["topic"], "sports")
        self.assertIn("cricket", a["signals"])
        self.assertEqual(a["citations"], ["https://example.org/a", "https://example.org/b"])
        self.assertNotIn("[1]", a["body"])
        self.assertNotIn("Ignored", a["body"])
        self.assertIn("travelling players.", a["body"])
        self.assertEqual(a["url"], URL)

    def test_rejects_date_rights_privacy_and_topic_issues(self):
        edits = [
            ('published: "2026-12-18', 'published: "2026-12-17'),
            ('updated: "2026-12-18', 'updated: "2026-12-19'),
            ("16:03:12+05:30", "16:03:12"),
            ("16:03 IST", "14:03 IST"),
            ("AllIndia.news.", "An Associated Wire."),
            ("canonical:", "canonical_wrong:"),
            ("## Sources", "## Unknown"),
            ("## Regular mode", "## An unusual layout"),
            ("en-IN", "ta-IN"),
            ("hosts local", "hosts a local"),
            ("town on", '"town on a hill" on'),
            ("town on", "town <script> on"),
            ("town on", "town a@example.org on"),
            ("town on", "town @contact on"),
            ("town on", "town 90000 00000 on"),
            ("town on", "town, 'That's right,' on"),
            ("Orbit hosted", "After a fatal incident, Orbit hosted"),
        ]
        for orig, changed in edits:
            with self.subTest(orig=orig), self.assertRaises(ValueError):
                edition.article(ARTICLE.replace(orig, changed), DAY, ROW)
        with self.assertRaisesRegex(ValueError, "date"):
            edition.same_day("2026-12-18T22:00:15+00:00", DAY)

    def test_format_is_reproducible_and_refuses_drift(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            day = root / DAY
            meta = {"date": DAY, "retrieved": DAY + "T20:00:00+05:30", "rows": [ROW]}
            acquire.save(day / "index.json", acquire.canonical(meta))
            with self.assertRaisesRegex(ValueError, "missing"):
                edition.build(DAY, root)
            self.assertEqual(edition.build(DAY, root, allow_partial=True)["excluded"]["missing"], 1)
            acquire.save(acquire.story_path(day, ROW["link"]), gzip.compress(ARTICLE.encode()))
            pack = edition.build(DAY, root)
            edition.store(pack, root)
            self.assertEqual(edition.load(DAY, root), pack)
            altered = json.loads(json.dumps(pack))
            altered["articles"][0]["title"] += " drift"
            with self.assertRaises(ValueError):
                edition.verify(altered)
            altered["digest"] = edition.digest({k: v for k, v in altered.items() if k != "digest"})
            with self.assertRaisesRegex(ValueError, "text"):
                edition.verify(altered)
            other = edition.build(DAY, root)
            other["retrieved_at"] = "2027-01-01T01:00:00+05:30"
            other["digest"] = edition.digest({k: v for k, v in other.items() if k != "digest"})
            with self.assertRaises(FileExistsError):
                edition.store(other, root)
            self.assertEqual(edition.load(DAY, root), pack)

    def test_wrong_section_and_unrelated_news(self):
        self.assertEqual(
            topic("Ice cream maker buys new stake", "Company reports profits", "Entertainment")[0],
            "current_affairs",
        )
        self.assertEqual(
            topic("Cinema star joins Netflix", "The actor gets his first film role", "Tech")[0],
            "entertainment",
        )
        self.assertEqual(topic("It rained yesterday", "The field is wet.", "Tech")[0], "other")
        self.assertNotEqual(
            topic("Hotels prepare for wedding season", "They opened today", "Business")[0], "sports"
        )

    def test_deduplication_keeps_better_corroboration_and_stable_order(self):
        a = edition.article(ARTICLE, DAY, ROW)
        b = {
            **a,
            "id": "second",
            "title": "Fans welcome local cricket tournament by Orbit Ltd",
            "citations": ["https://example.org/c"],
        }
        c = {**a, "id": "third", "title": "Different headline", "citations": [a["citations"][1]]}
        d = {**c, "id": "fourth", "title": "Another cricket event", "citations": ["https://else.test"]}
        self.assertEqual(deduplicate([a, b, c, d]), deduplicate([d, c, b, a]))
        self.assertEqual({x["id"] for x in deduplicate([a, b, c, d])}, {a["id"], d["id"]})

    def test_cache_resume_without_network(self):
        class FakeSite:
            license = "fixture"

            def __init__(self):
                self.calls = []

            def get(self, url):
                self.calls.append(url)
                return LABEL.format(title=TITLE, url=URL) if "/2026/" in url else ARTICLE

        site = FakeSite()
        with (
            tempfile.TemporaryDirectory() as folder,
            patch.object(acquire, "CACHE", Path(folder)),
            patch("builtins.print"),
        ):
            acquire.acquire(site, DAY)
            acquire.acquire(site, DAY)
            self.assertEqual(len(site.calls), 2)
            edition.verify(edition.build(DAY, Path(folder)))


if __name__ == "__main__":
    unittest.main()
