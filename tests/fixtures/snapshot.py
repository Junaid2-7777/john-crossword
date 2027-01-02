"""A three-page publisher with on-time, revised and late news."""

from news import acquire
from tests.fixtures.news import acquire_at

DAY = "2027-01-05"
INDEXED = f"{DAY}T09:45:30+05:30"
TITLE = "City library opens a new reading room"


class FakeSite:
    license = "fixture"

    def __init__(self):
        self.calls = []
        self.pages = {}
        rows = []
        for slug, published, updated in (
            ("timely", INDEXED, INDEXED),
            ("revision", f"{DAY}T04:15:00+00:00", f"{DAY}T04:15:30.000001+00:00"),
            ("late", f"{DAY}T09:45:31+05:30", f"{DAY}T09:45:31+05:30"),
        ):
            path = f"/news/{slug}/"
            url = acquire.BASE + path
            rows.append(f"- [{TITLE}]({url}index.md): News. (India, 05 January 2027, 09:45 IST)")
            # The late revision would normally win deduplication on corroboration.
            extra = "2. [City](https://example.org/city)" if slug == "revision" else ""
            self.pages[path + "index.md"] = f"""---
canonical: "{url}"
url: "{url}index.md"
site: "AllIndia.news"
language: "en-IN"
published: "{published}"
updated: "{updated}"
---
# {TITLE}
_Readers visited the room._

Published 05 January 2027, 09:45 IST by AllIndia.news.

## Regular mode
{"Residents brought books for the new library shelves. " * 9}

## Sources
1. [Library](https://example.org/library)
{extra}
"""
        self.pages["/news/2027/01/05/index.md"] = "\n".join(rows)

    def get(self, path):
        self.calls.append(path)
        return self.pages[path]


def collect(site, **kwargs):
    acquire_at(site, DAY, INDEXED, **kwargs)
