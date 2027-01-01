"""Build and verify a self-contained, credited reading edition from the private cache."""

from __future__ import annotations

import argparse
import collections
import datetime as dt
import gzip
import hashlib
import json
import re
from pathlib import Path
from urllib.parse import urlsplit

from .acquire import BASE, CACHE, IST, canonical, check_archive_date, english_day, save, story_path
from .topics import CORE, SENSITIVE, deduplicate, topic

ROOT = Path(__file__).resolve().parents[1]
PACKS = ROOT / "data" / "news"
ATTRIBUTION = {
    "author": "AllIndia.news",
    "license": "https://creativecommons.org/licenses/by/4.0/",
    "scope": BASE + "/license/",
    "changes": "Regular article text with citation markers, headings and extra spacing removed. "
    "Lead included once. Derived puzzle clues are adaptations. Each article links to its original.",
}
QUOTE = re.compile(r'["“”«»„]|(?<!\w)[‘\'](?=\w)[^\n]{1,}?[’\'](?!\w)')
PERSONAL = re.compile(
    r"@\w|\b[\w.-]+@[\w.-]+\.\w+\b|(?<!\d)(?:\+?91[- ]?)?[6-9](?:[- ]?\d){9}\b|"
    r"\b(?:contact|helpline|hotline|phone|mobile|dial|control room)\D{0,30}[\d -]{6,}"
    r"|\b(?:instagram|twitter|snapchat)\s+(?:handle|username)\b",
    re.IGNORECASE,
)
STORY = re.compile(r"https://allindia\.news/news/[a-z0-9-]+/")
SOURCE = re.compile(r"(?m)^\s*\d+\. \[.*?\]\((https?://\S+)\)(?: \(.+\))?\s*$")


def digest(obj) -> str:
    return hashlib.sha256(canonical(obj)).hexdigest()


def same_day(when: str, day: str):
    instant = dt.datetime.fromisoformat(when.replace("Z", "+00:00"))
    if (
        instant.tzinfo is None
        or instant.date().isoformat() != day
        or instant.astimezone(IST).date().isoformat() != day
    ):
        raise ValueError("date")


def source_meta(front: str) -> dict[str, str]:
    return dict(re.findall(r'(?m)^(\w+): "(.*)"$', front))


def clean(s: str) -> str:
    return " ".join(re.sub(r"\s*\[\d+\]", "", s).split())


def article(md: str, day: str, row: dict) -> dict:
    """All input is treated as data. Never request URLs discovered in an article body."""
    parts = md.replace("\r\n", "\n").split("\n---\n", 1)
    if len(parts) != 2:
        raise ValueError("header")
    md = parts[1].strip()
    meta = source_meta(parts[0])
    url = BASE + row["link"]
    if (
        not STORY.fullmatch(url)
        or meta.get("canonical") != url
        or meta.get("url") != url + "index.md"
        or meta.get("site") != "AllIndia.news"
        or not meta.get("language", "").startswith("en")
    ):
        raise ValueError("origin")
    for key in ("published", "updated"):
        same_day(meta.get(key, ""), day)
    instant = dt.datetime.fromisoformat(meta["published"]).astimezone(IST)
    label = english_day(instant)
    dates = (label, f"0{label}") if instant.day < 10 else (label,)
    minute = instant.strftime("%H:%M")
    bylines = (f"Published {date}, {minute} IST by AllIndia.news." for date in dates)
    if not any(byline in md for byline in bylines) or minute != row["time"]:
        raise ValueError("byline")
    title = md.split("\n", 1)[0].removeprefix("# ").strip()
    if title != row["title"] or not 12 <= len(title) <= 180:
        raise ValueError("title")
    intro, sep, regular = md.partition("\n## Regular mode")
    if not sep or "\n## Sources" not in regular:
        raise ValueError("format")
    lead = re.search(r"(?m)^_(.+)_$", intro)
    if not lead:
        raise ValueError("lead")
    article_text = regular.split("\n## ", 1)[0]
    paragraphs = [
        clean(line) for line in article_text.splitlines() if line.strip() and not line.startswith("#")
    ]
    standfirst = clean(lead[1])
    if not paragraphs or not 65 <= len(" ".join(paragraphs).split()) <= 1600:
        raise ValueError("length")
    if standfirst not in " ".join(paragraphs):
        paragraphs.insert(0, standfirst)
    body = "\n\n".join(paragraphs)
    combined = title + "\n" + body
    if QUOTE.search(combined) or re.search(r'https?://|\]\(|[<>]|^>\s|^["“]', combined, re.M):
        raise ValueError("quoted_or_embedded")
    if PERSONAL.search(combined) or SENSITIVE.search(title + " " + standfirst):
        raise ValueError("editorial")
    urls = SOURCE.findall(regular.split("\n## Sources", 1)[1].split("\n## ", 1)[0])
    refs = []
    for ref in urls:
        info = urlsplit(ref)
        if (
            info.hostname
            and not info.username
            and not info.password
            and info.port is None
            and "@" not in ref
        ):
            refs.append(info._replace(query="", fragment="").geturl())
    if not refs:
        raise ValueError("no_references")
    section = meta.get("section") or row["section"]
    subject, signals = topic(title, body, section)
    return {
        "id": digest(url)[:16],
        "url": url,
        "title": title,
        "body": body,
        "section": section,
        "published_date": day,
        "published_at": meta["published"],
        "updated_at": meta["updated"],
        "citations": sorted(set(refs)),
        "topic": subject,
        "signals": signals,
        "text_hash": digest([title, body]),
    }


def _index_cutoff(when: str, day: str) -> dt.datetime:
    if not isinstance(when, str) or not when.endswith("+05:30"):
        raise ValueError("Index retrieval must have an IST offset of +05:30")
    instant = dt.datetime.fromisoformat(when)
    if instant.tzinfo != IST or instant.date().isoformat() != day:
        raise ValueError("Index retrieval must be on the edition day in IST")
    return instant


def _after_index(page: dict, cutoff: dt.datetime) -> bool:
    return any(dt.datetime.fromisoformat(page[key]) > cutoff for key in ("published_at", "updated_at"))


def _archive_gaps(home, index, missing):
    receipt = home / "acquisition.json"
    report = json.loads(receipt.read_bytes()) if receipt.is_file() else {}
    absent = report.get("unavailable")
    if not absent:
        return []
    if (
        report.get("date") != index["date"]
        or not report.get("finished")
        or report.get("requested") != len(index["rows"])
        or report.get("index_digest") != digest(index)
        or not isinstance(absent, dict)
        or absent.keys() != missing.keys()
        or not isinstance(report.get("errors"), list)
        or len(missing) != len(report["errors"])
    ):
        raise ValueError("Archive evidence differs from the completed index sweep")
    records = []
    for link, position in missing.items():
        codes = absent[link]
        if (
            not isinstance(codes, list)
            or len(codes) != 2
            or [link, f"HTTP {codes[1]}"] not in report["errors"]
        ):
            raise ValueError("Missing archive response")
        records.append({"url": BASE + link + "index.md", "position": position, "statuses": codes})
    return records


def _verify_gaps(pack):
    check_archive_date(pack["date"], pack["retrieved_at"])
    records = pack.get("unavailable")
    count = pack["excluded"].get("unavailable")
    if (
        "coverage_through" in pack
        or not isinstance(records, list)
        or not records
        or type(count) is not int
        or count != len(records)
    ):
        raise ValueError("Invalid archive exclusion count or date")
    seen = {a["url"] + "index.md" for a in pack["articles"]}
    previous = 0
    for record in records:
        if not isinstance(record, dict):
            raise ValueError("Invalid archive exclusion record")
        pos, url, codes = record.get("position"), record.get("url"), record.get("statuses")
        if (
            type(pos) is not int
            or not previous < pos <= pack["index_count"]
            or not isinstance(url, str)
            or not url.endswith("index.md")
            or not STORY.fullmatch(url.removesuffix("index.md"))
            or url in seen
            or not isinstance(codes, list)
            or len(codes) != 2
            or any(type(code) is not int or code not in (404, 410) for code in codes)
        ):
            raise ValueError("Invalid archive exclusion evidence")
        seen.add(url)
        previous = pos


def build(
    day: str, cache: Path = CACHE, *, allow_partial=False, as_indexed=False, archived=False
) -> dict:
    if dt.date.fromisoformat(day).isoformat() != day:
        raise ValueError("Use YYYY-MM-DD")
    if archived and (as_indexed or allow_partial):
        raise ValueError("Archive checks require the complete historical edition")
    home = cache / day
    index = json.loads((home / "index.json").read_bytes())
    if index["date"] != day:
        raise ValueError("Index date mismatch")
    if archived:
        check_archive_date(day, index.get("retrieved"))
    cutoff = _index_cutoff(index.get("retrieved"), day) if as_indexed else None
    counts = collections.Counter()
    raw = []
    missing = {}
    for position, row in enumerate(index["rows"], 1):
        path = story_path(home, row["link"])
        if not path.exists():
            missing[row["link"]] = position
            continue
        try:
            page = article(gzip.decompress(path.read_bytes()).decode(), day, row)
            # A later revision could otherwise displace a timely report during deduplication.
            if cutoff is not None and _after_index(page, cutoff):
                counts["after_index"] += 1
                continue
            raw.append(page)
        except ValueError as exc:
            counts[str(exc)] += 1
    gaps = _archive_gaps(home, index, missing) if archived and missing else []
    if missing:
        counts["unavailable" if gaps else "missing"] = len(missing)
    if not allow_partial and counts["missing"]:
        raise ValueError(
            f"{counts['missing']} article pages missing from {day}, finish acquisition first"
        )
    pages = deduplicate(raw)
    counts["duplicate_event"] = len(raw) - len(pages)
    pack = {
        "schema": 1,
        "date": day,
        "credit": ATTRIBUTION,
        "retrieved_at": index["retrieved"],
        "index_count": len(index["rows"]),
        "index_hash": digest(index["rows"]),
        "excluded": dict(counts),
        "articles": pages,
        "counts": dict(collections.Counter(row["topic"] for row in pages)),
    }
    if as_indexed:
        pack["coverage_through"] = index["retrieved"]
    if gaps:
        pack["unavailable"] = gaps
        _verify_gaps(pack)
    pack["digest"] = digest(pack)
    return pack


def verify(pack: dict):
    if pack["schema"] != 1 or pack["credit"] != ATTRIBUTION:
        raise ValueError("Unsupported edition")
    if pack["digest"] != digest({k: v for k, v in pack.items() if k != "digest"}):
        raise ValueError("Edition content differs from its manifest")
    pages = pack["articles"]
    day = pack["date"]
    cutoff = None
    if "coverage_through" in pack:
        if pack["coverage_through"] != pack.get("retrieved_at"):
            raise ValueError("Coverage cutoff differs from index retrieval")
        cutoff = _index_cutoff(pack["coverage_through"], day)
    if pack["excluded"].get("missing"):
        raise ValueError("Incomplete edition. Finish acquisition first")
    if "unavailable" in pack or "unavailable" in pack["excluded"]:
        _verify_gaps(pack)
    if not pages or len({a["id"] for a in pages}) != len(pages):
        raise ValueError("Empty or duplicated article ID")
    if len(pages) + sum(pack["excluded"].values()) != pack["index_count"]:
        raise ValueError("Edition totals disagree")
    counts = collections.Counter(a["topic"] for a in pages)
    if counts != pack["counts"] or not set(counts) <= set(CORE) | {"other"}:
        raise ValueError("Invalid topic totals")
    for a in pages:
        if not STORY.fullmatch(a["url"]) or a["id"] != digest(a["url"])[:16]:
            raise ValueError("Wrong story origin")
        if a["published_date"] != day or not a["title"] or not a["body"]:
            raise ValueError("Article missing its date, title or body")
        same_day(a["published_at"], day)
        same_day(a["updated_at"], day)
        if cutoff is not None and _after_index(a, cutoff):
            raise ValueError("Article published or updated after index retrieval")
        if a["text_hash"] != digest([a["title"], a["body"]]):
            raise ValueError("Modified article text")
        text = a["title"] + "\n" + a["body"]
        if PERSONAL.search(text) or QUOTE.search(text):
            raise ValueError("Unfiltered quotation or contact details")
        if not a["citations"] or not all(
            re.fullmatch(r"https?://[^?#@\s]+", link) for link in a["citations"]
        ):
            raise ValueError("Invalid publisher reference")


def load(day: str, root: Path = PACKS) -> dict:
    if dt.date.fromisoformat(day).isoformat() != day:
        raise ValueError("Use YYYY-MM-DD")
    pack = json.loads(gzip.decompress((root / f"{day}.json.gz").read_bytes()))
    if pack["date"] != day:
        raise ValueError("Edition date mismatch")
    verify(pack)
    return pack


def store(pack: dict, root: Path = PACKS):
    verify(pack)
    path = root / (pack["date"] + ".json.gz")
    if path.exists() and load(pack["date"], root)["digest"] != pack["digest"]:
        raise FileExistsError(f"Refusing to overwrite an existing edition at {path}")
    save(path, gzip.compress(canonical(pack), compresslevel=9, mtime=0))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("dates", nargs="+")
    p.add_argument("--report", action="store_true", help="Inspect the private cache without sealing")
    args = p.parse_args()
    for key in args.dates:
        result = build(key, allow_partial=args.report)
        print(key, len(result["articles"]), result["counts"], result["excluded"])
        if not args.report:
            store(result)
