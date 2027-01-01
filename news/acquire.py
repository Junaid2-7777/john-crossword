"""Acquire original AllIndia.news stories. Single origin, bounded retries, local cache.

Run from the project root with python -m news.acquire 2026-12-18 [more dates].
This tool is deliberately separate from the reader. No runtime network dependency.
"""

from __future__ import annotations

import argparse
import collections
import datetime as dt
import gzip
import hashlib
import http.client
import json
import os
import re
import time
import urllib.robotparser
from collections.abc import Iterator
from pathlib import Path

HOST = "allindia.news"
BASE = "https://" + HOST
AGENT = "JohnCrossword/1.0 (+https://github.com/Junaid2-7777/john-crossword)"
IST = dt.timezone(dt.timedelta(hours=5, minutes=30))
MONTHS = "January February March April May June July August September October November December".split()
CACHE = Path(__file__).resolve().parents[1] / ".work" / "archive"
SECTIONS = ("Entertainment", "India Sport", "World Sport", "Business", "Tech", "India", "World")
LINK = re.compile(
    r"^- \[(.+?)\]\(https://allindia\.news(/news/[a-z0-9-]+/)index\.md\): .*"
    r" \(([^,()]+), (\d{1,2} \w+ \d{4}), (\d\d:\d\d) IST\)\s*$"
)


def stamp() -> str:
    return dt.datetime.now(IST).isoformat(timespec="seconds")


def english_day(date: dt.date) -> str:
    """The source's format is independent of the machine's language."""
    return f"{date.day} {MONTHS[date.month - 1]} {date.year}"


def canonical(obj) -> bytes:
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode()


def save(path: Path, content: bytes):
    path.parent.mkdir(exist_ok=True, parents=True)
    temp = path.with_suffix(path.suffix + f".{os.getpid()}.part")
    temp.write_bytes(content)
    temp.replace(path)


def story_path(home: Path, link: str) -> Path:
    return home / "articles" / (hashlib.sha256(link.encode()).hexdigest()[:24] + ".md.gz")


def parse_index(markdown: str, date: str) -> list[dict]:
    d = dt.date.fromisoformat(date)
    rows = {}
    for line in markdown.splitlines():
        m = LINK.match(line)
        if not m:
            continue
        title, link, tag, day, minute = m.groups()
        if day.lstrip("0") != english_day(d):
            continue
        rows[link] = {"title": title, "link": link, "section": tag, "time": minute}
    if not rows:
        raise ValueError(f"No dated original story links for {date}")
    return list(rows.values())


def crawl_order(rows: list[dict]) -> Iterator[dict]:
    """Collect core subjects first, interleaving sections for interruptible pilots."""
    groups = collections.defaultdict(collections.deque)
    for row in rows:
        groups[row["section"]].append(row)
    for keys in (SECTIONS[:5], SECTIONS[5:], sorted(set(groups) - set(SECTIONS))):
        while any(groups[name] for name in keys):
            for name in keys:
                if groups[name]:
                    yield groups[name].popleft()


class Site:
    def __init__(self, interval=1.0):
        self.interval = max(0.8, interval)
        self.last = 0.0
        self.conn = http.client.HTTPSConnection(HOST, timeout=22)
        self.rules = urllib.robotparser.RobotFileParser()
        self.rules.parse(self.get("/robots.txt").splitlines())
        self.interval = max(self.interval, self.rules.crawl_delay(AGENT) or 0)
        self.license = self.get("/LICENSE.txt")
        if "https://allindia.news/news/" not in self.license or "CC BY 4.0" not in self.license:
            raise RuntimeError("Check the current scope of the publisher's reuse terms")

    def get(self, path):
        if not re.fullmatch(r"/(?:robots\.txt|LICENSE\.txt|news/[a-z0-9/-]+/index\.md)", path):
            raise ValueError("Unexpected publisher path")
        if path != "/robots.txt" and not self.rules.can_fetch(AGENT, BASE + path):
            raise PermissionError(path)
        for attempt in range(4):
            delay = self.interval - (time.monotonic() - self.last)
            if delay > 0:
                time.sleep(delay)
            self.last = time.monotonic()
            retry = 0
            try:
                self.conn.request("GET", path, headers={"User-Agent": AGENT, "Accept-Encoding": "gzip"})
                resp = self.conn.getresponse()
                data = resp.read(4_000_000)
                if resp.status == 200:
                    if resp.getheader("Content-Encoding") == "gzip":
                        data = gzip.decompress(data)
                    return data.decode("utf8")
                if resp.status in {401, 403}:
                    raise PermissionError(f"Publisher declined {path}")
                if resp.status not in {429, 500, 502, 503, 504}:
                    raise ValueError(f"HTTP {resp.status}")
                wait = resp.getheader("Retry-After", "")
                retry = int(wait) if wait.isnumeric() else 60
            except PermissionError:
                raise
            except (OSError, http.client.HTTPException):
                self.conn.close()
            time.sleep(max(retry, 3 * 2**attempt))
        raise RuntimeError(f"Publisher unavailable for {path}. Rerun later to resume.")


def acquire(site: Site, day: str, *, refresh_index=False, cap=0, core=False, cache: Path | None = None):
    d = dt.date.fromisoformat(day)
    if d.isoformat() != day or d > dt.datetime.now(IST).date() or d < dt.date(2026, 12, 11):
        raise ValueError("Outside the available original-story archive")
    home = (CACHE if cache is None else cache) / day
    index = home / "index.json"
    if not index.exists() or refresh_index:
        md = site.get(f"/news/{d:%Y/%m/%d}/index.md")
        rows = parse_index(md, day)
        save(index, canonical({"date": day, "retrieved": stamp(), "rows": rows}))
        save(home / "license.txt", site.license.encode())
    rows = json.loads(index.read_bytes())["rows"]
    targets = [row for row in crawl_order(rows) if not core or row["section"] in SECTIONS[:5]]
    if cap:
        targets = targets[:cap]
    print(stamp(), day, "index", len(rows), "requested", len(targets), flush=True)
    errors = []
    for i, row in enumerate(targets, 1):
        path = story_path(home, row["link"])
        if path.exists():
            continue
        try:
            page = site.get(row["link"] + "index.md")
            if not page.startswith("---") or "\n## Sources" not in page:
                raise ValueError("Unrecognized format")
            save(path, gzip.compress(page.encode(), mtime=0))
        except ValueError as err:
            errors.append([row["link"], str(err)])
        if i % 50 == 0:
            print(stamp(), day, i, "/", len(targets), "errors", len(errors), flush=True)
    report = {"date": day, "finished": stamp(), "requested": len(targets), "errors": errors}
    save(home / "acquisition.json", canonical(report))
    print(stamp(), day, "done", len(targets) - len(errors), flush=True)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("dates", nargs="+")
    p.add_argument(
        "--refresh-index", action="store_true", help="Rescan a growing edition before sealing"
    )
    p.add_argument("--core", action="store_true", help="Only the five principal sections")
    p.add_argument("--cap", type=int, default=0)
    p.add_argument("--interval", type=float, default=1.0)
    args = p.parse_args()
    site = Site(args.interval)
    for day in args.dates:
        acquire(site, day, cap=args.cap, core=args.core, refresh_index=args.refresh_index)


if __name__ == "__main__":
    main()
