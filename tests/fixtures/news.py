"""Synthetic publication inputs and helpers for isolated news archives."""

import datetime as dt
from unittest.mock import patch

from news import acquire, edition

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


def acquire_at(site, day, when, **kwargs):
    """Read a synthetic publisher at a fixed time, independent of the system clock."""
    with patch.object(acquire, "dt", wraps=dt) as clock, patch("builtins.print"):
        clock.datetime.now.return_value = dt.datetime.fromisoformat(when)
        clock.datetime.fromisoformat.side_effect = dt.datetime.fromisoformat
        acquire.acquire(site, day, **kwargs)


def reseal(record):
    record["digest"] = edition.digest({k: v for k, v in record.items() if k != "digest"})
