"""Count historical CommonsWire candidates without publishing any article text.

Run from the repo root with python -m tools.history_audit --fetch.
Only this optional study needs PyArrow. The engine remains offline.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import tempfile
import unicodedata
from collections import Counter
from datetime import date, timedelta
from itertools import groupby
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import urlopen

from creator.layout import generate
from creator.terms import shortlist
from news.acquire import IST
from news.edition import PERSONAL, QUOTE
from news.topics import CORE, SENSITIVE, deduplicate, topic
from tools.benchmark_study import StudyLog

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / ".work" / "history"
REPORT = ROOT / "docs" / "build" / "history_counts.json"
RELEASE = "6c8ccecb9c524e0fc012e9beab03a60774bae405"  # v0.3.0
CUTOFF = date(2026, 11, 30)
API = "https://huggingface.co/api/datasets/obadakr/commonswire"
DATA = "https://huggingface.co/datasets/obadakr/commonswire/resolve"
TAKEDOWNS = "https://raw.githubusercontent.com/obadaKraishan/commonswire/main/data/takedowns.csv"
SHARDS = (
    "c78ecee0f1ca63d512c8fe10feab8fae0ee3eb5ef880ef1eca34082ac7495968",
    "4c02215ae0396a56f4b2f1e5a5d8dba3dc1f399ab71163360b8f59af794233cc",
    "11afee753095c673a0f010e8748271111be2e8a1fc3b9b623a44348a1f731df9",
    "e78d2836894893559bb8f292f3b5a5dad4c5cad2b236d8bc8b8ad4906b16d1b1",
    "3b416dc1a2a03104c50392fe68a97e9caba4aa6d93d2cd064dc17dbf384259d3",
    "ceaf1e13f423fefbe35061c4eb790f08e19a6c4a2a656ed7bfd62dc3c761261c",
)
PUBLISHERS = {
    "360info": ("360info.org", "4.0"),
    "africasacountry": ("africasacountry.com", "4.0"),
    "balkandiskurs": ("balkandiskurs.com", "3.0"),
    "globalvoices": ("globalvoices.org", "3.0"),
    "scidevnet": ("www.scidev.net", "2.0"),
    "wikinews_en": ("en.wikinews.org", "2.5"),
}
DATE_ONLY = {"africasacountry", "wikinews_en"}
PROFILES = ("as_dated", "full_length", "known_clock", "same_ist", "strict_time", "editorial")
CONDITIONAL_COUNTS = """
    one_each_8_eligible_events eligible_floor eligible_target
    shortlist_floor shortlist_target shortlist_floor_since_2020 shortlist_floor_25_two_each
    layout_floor layout_from_target_pool layout_target layout_budget_exhausted
""".split()
COLUMNS = """
    id source_id language kind status title text url authors translators license license_url credit_line
    content_hash near_duplicates published_at updated_at retrieved_at
""".split()
EMBEDDED = re.compile(r'https?://|\]\(|[<>]|^>\s|^["“]', re.M)


def get_json(url):
    with urlopen(url, timeout=30) as response:
        return json.load(response)


def verified_file(path, url, checksum):
    if not path.exists():
        with urlopen(url, timeout=90) as response, path.open("xb") as out:
            while chunk := response.read(262144):
                out.write(chunk)
    with path.open("rb") as source:
        if hashlib.file_digest(source, "sha256").hexdigest() != checksum:
            raise ValueError(f"Digest mismatch for {path.name}")
    return path


def exclusions(home: Path):
    """Read only the current removal and edit metadata, never current article files."""
    refs = get_json(f"{API}/refs")
    head = next(item["targetCommit"] for item in refs["branches"] if item["name"] == "main")
    info = next(row for row in get_json(f"{API}/tree/{head}") if row["path"] == "changes.csv")
    digest = info["lfs"]["oid"]
    changes = verified_file(home / "changes.csv", f"{DATA}/{head}/changes.csv", digest)
    blocked = {}
    actions = Counter(dict.fromkeys(("changed", "withdrawn", "taken_down", "removed"), 0))
    latest = (0, 0, 0)
    with changes.open(encoding="utf-8", newline="") as stream:
        for entry in csv.DictReader(stream):
            version = tuple(map(int, entry["version"].split(".")))
            latest = max(latest, version)
            action = entry["change"]
            if action == "new" or (action == "changed" and version <= (0, 3, 0)):
                continue
            if action not in {"changed", "withdrawn", "taken_down", "removed"}:
                raise ValueError("Unrecognized CommonsWire change")
            actions[action] += 1
            blocked[entry["id"]] = action
    if latest < (0, 3, 0):
        raise ValueError("Missing release history")
    with urlopen(TAKEDOWNS, timeout=30) as response:
        data = response.read()
    reader = csv.DictReader(data.decode("utf-8").splitlines())
    if "id" not in (reader.fieldnames or []):
        raise ValueError("Invalid takedown file")
    takedowns = {entry["id"] for entry in reader}
    blocked.update(dict.fromkeys(takedowns, "taken_down"))
    return blocked, {
        "revision": head,
        "changes_sha256": digest,
        "latest_version": ".".join(map(str, latest)),
        "actions": dict(actions),
        "takedown_sha256": hashlib.sha256(data).hexdigest(),
        "takedown_ids": len(takedowns),
    }


def english_rows(home: Path, counts: Counter):
    import pyarrow as pa
    import pyarrow.parquet as pq

    pa.set_cpu_count(1)
    pa.set_io_thread_count(1)
    previous = None
    for index, digest in enumerate(SHARDS):
        name = f"train-{index:05d}-of-00006.parquet"
        path = verified_file(home / name, f"{DATA}/{RELEASE}/data/by/{name}", digest)
        with pq.ParquetFile(path) as source:
            for batch in source.iter_batches(batch_size=128, columns=COLUMNS, use_threads=False):
                counts["by_rows"] += len(batch)
                for row in batch.to_pylist():
                    if row["language"] != "en":
                        continue
                    counts["english"] += 1
                    stamp = row["published_at"]
                    if stamp is None or stamp.utcoffset() != timedelta(0):
                        raise ValueError("Invalid publication timestamp")
                    day = stamp.astimezone(IST).date()
                    if day > CUTOFF or (previous and day < previous):
                        raise ValueError("Unexpected row outside the sorted historical window")
                    previous = day
                    yield day, row


def credited(row):
    host, version = PUBLISHERS[row["source_id"]]
    if row["source_id"] == "wikinews_en" and row["published_at"].date() >= date(2024, 12, 17):
        version = "4.0"
    url = urlsplit(row["url"])
    return (
        url.scheme == "https"
        and url.netloc == host
        and row["license"] == f"CC-BY-{version}"
        and row["license_url"] == f"https://creativecommons.org/licenses/by/{version}/"
        and all(
            value in row["credit_line"]
            for value in (
                row["title"],
                row["url"],
                f"CC BY {version}",
                *row["authors"],
                *row["translators"],
            )
        )
        and (row["source_id"] == "wikinews_en" or bool(row["authors"]))
    )


def time_screen(row, day):
    published, updated, fetched = (row[k] for k in ("published_at", "updated_at", "retrieved_at"))
    if row["source_id"] in DATE_ONLY:
        return 1, "date_only"
    if not fetched or fetched.utcoffset() != timedelta(0) or published > fetched:
        return 2, "inconsistent_times"
    if updated is not None:
        if updated.utcoffset() != timedelta(0) or not published <= updated <= fetched:
            return 2, "inconsistent_times"
        if updated.astimezone(IST).date() != day:
            return 2, "off_day_update"
    if updated is None:
        return 3, "no_update_time"
    if published.date() != day or updated.date() != day:
        return 3, "utc_ist_differ"
    return None


def stage(row, day, blocked, seen, rejected):
    """Assign the strongest passed screen. Counts record only the first failure."""
    if row["id"] in blocked:
        rejected[blocked[row["id"]]] += 1
        return -1
    if row["status"] != "live":
        rejected["not_live"] += 1
        return -1
    if row["kind"] != "news":
        rejected["not_news"] += 1
        return -1
    if not credited(row):
        rejected["credit_or_origin"] += 1
        return -1
    text = row["text"]
    content = hashlib.sha256(unicodedata.normalize("NFC", text).encode()).hexdigest()
    if content != row["content_hash"]:
        raise ValueError("Invalid article digest")
    if row["near_duplicates"]:
        rejected["near_duplicate_flag"] += 1
        return -1
    if row["id"] in seen or content in seen:
        rejected["duplicate_id_or_text"] += 1
        return -1
    seen.update((row["id"], content))
    words = len(text.split())
    if not 65 <= words <= 1600:
        rejected["too_short" if words < 65 else "too_long"] += 1
        return 0
    if not 12 <= len(row["title"]) <= 180:
        rejected["title_length"] += 1
        return 0
    if problem := time_screen(row, day):
        level, reason = problem
        rejected[reason] += 1
        return level
    combined = row["title"] + "\n" + text
    if QUOTE.search(combined) or EMBEDDED.search(combined):
        rejected["quoted_or_embedded"] += 1
        return 4
    if PERSONAL.search(combined) or SENSITIVE.search(row["title"] + " " + text[:380]):
        rejected["editorial"] += 1
        return 4
    return 5


def geometry(entries, target):
    # The constructor requires a cue. Use identical one-character sentinels with
    # zero clue merit only in memory. No clue or puzzle is approved or exported.
    cue = [{"cue": "direct", "clue": "?", "quality": 0.0}]
    layouts, stats = generate(
        [dict(item, variants=cue) for item in entries], seed=0, limit=16 if target else 1, max_nodes=2000
    )
    if not layouts:
        return 0, stats["budget_exhausted"]
    topics = {item["answer"]: item["topic"] for item in entries}
    picked = (Counter(topics[word["answer"]] for word in layout["words"]) for layout in layouts)
    return max(min(counts[t] for t in CORE) for counts in picked), False


def measure(day, rows, result):
    if not rows:
        return
    articles = deduplicate(rows)
    n = len(articles)
    total = result["totals"]
    total["days"] += 1
    total["input"] += len(rows)
    total["duplicate_events"] += len(rows) - n
    total["events"] += n
    if n > total["peak_events"]:
        total["peak_events"] = n
        result["peak_day"] = day.isoformat()
    result["topics"].update(row["topic"] for row in articles)
    result["sources"].update(row["source"] for row in articles)
    flags = result["dates"]
    topics = Counter(row["topic"] for row in articles)
    smallest = min(topics[t] for t in CORE)
    flags["events_8"] += n >= 8
    flags["events_25"] += n >= 25
    flags["one_each"] += smallest >= 1
    flags["events_8_one_each"] += n >= 8 and smallest >= 1
    flags["two_each"] += smallest >= 2
    flags["events_25_two_each"] += n >= 25 and smallest >= 2
    for t in CORE:
        flags[f"{t}_two"] += topics[t] >= 2
        flags[f"events_25_{t}_two"] += n >= 25 and topics[t] >= 2
    if n < 8 or smallest < 1:
        return
    selected, stats = shortlist({"articles": articles})
    eligible = stats["eligible_stories"]
    qualified = sum(eligible.values()) >= 8
    flags["one_each_8_eligible_events"] += qualified
    flags["eligible_floor"] += qualified and min(eligible.values()) >= 1
    flags["eligible_target"] += n >= 25 and qualified and min(eligible.values()) >= 2
    selected_topics = {item["event_id"]: item["topic"] for item in selected}
    counts = Counter(selected_topics.values())
    lowest = min(counts[t] for t in CORE)
    if len(selected_topics) < 8 or lowest < 1:
        return
    target = n >= 25 and lowest >= 2
    flags["shortlist_floor"] += 1
    flags["shortlist_target"] += target
    flags["shortlist_floor_25_two_each"] += n >= 25 and smallest >= 2
    flags["shortlist_floor_since_2020"] += day.year >= 2020
    coverage, exhausted = geometry(selected, target)
    flags["layout_floor"] += coverage >= 1
    flags["layout_from_target_pool"] += target and coverage >= 1
    flags["layout_target"] += target and coverage >= 2
    flags["layout_budget_exhausted"] += exhausted
    result["floor_dates"].append(day.isoformat())
    if target:
        result["target_dates"].append(day.isoformat())


def audit(home: Path):
    blocked, updates = exclusions(home)
    files = (
        "creator/layout.py",
        "creator/terms.py",
        "creator/validation.py",
        "news/edition.py",
        "news/topics.py",
        "solver/reader.py",
    )
    fingerprints = {
        f: hashlib.sha256((ROOT / f).read_text(encoding="utf-8").encode()).hexdigest() for f in files
    }
    rows = Counter()
    rejected = Counter(dict.fromkeys((*updates["actions"], "duplicate_id_or_text"), 0))
    seen = set()
    results = {
        p: {
            "totals": Counter(),
            "topics": Counter(),
            "sources": Counter(),
            "dates": Counter(dict.fromkeys(CONDITIONAL_COUNTS, 0)),
            "floor_dates": [],
            "target_dates": [],
        }
        for p in PROFILES
    }
    peak = {"source_day_rows": 0}
    for day, items in groupby(english_rows(home, rows), key=lambda pair: pair[0]):
        rows["english_dates"] += 1
        pools = [[] for _ in PROFILES]
        stamps = Counter()
        for _, row in items:
            stamps[row["source_id"], row["published_at"]] += 1
            level = stage(row, day, blocked, seen, rejected)
            if level < 0:
                continue
            subject, _ = topic(row["title"], row["text"], "")
            story = {
                "id": row["id"],
                "source": row["source_id"],
                "title": row["title"],
                "body": row["text"],
                "topic": subject,
                "citations": [],
            }
            for pool in pools[: level + 1]:
                pool.append(story)
        sources = Counter()
        for (source, _), count in stamps.items():
            sources[source] += count
        source, n = sources.most_common(1)[0]
        if n > peak["source_day_rows"]:
            peak = {
                "source_day_rows": n,
                "day": day.isoformat(),
                "source": source,
                "same_second_max": max(v for (s, _), v in stamps.items() if s == source),
            }
        for name, pool in zip(PROFILES, pools, strict=True):
            measure(day, pool, results[name])
    accepted = results["editorial"]["totals"]["input"]
    if rows["by_rows"] != 291909 or rows["english"] != sum(rejected.values()) + accepted:
        raise ValueError("Row totals disagree")
    for group in results.values():
        totals, days = group["totals"], group["dates"]
        if (
            totals["input"] - totals["duplicate_events"] != totals["events"]
            or sum(group["sources"].values()) != totals["events"]
            or sum(group["topics"].values()) != totals["events"]
            or days["layout_target"] > days["shortlist_target"]
            or days["shortlist_target"] > days["events_25_two_each"]
            or days["layout_floor"] > days["shortlist_floor"]
            or days["shortlist_floor"] > days["eligible_floor"]
        ):
            raise ValueError("Inconsistent daily counts")
    return {
        "dataset": "obadakr/commonswire",
        "release": RELEASE,
        "engine_sha256_lf": fingerprints,
        "cutoff_ist": CUTOFF.isoformat(),
        "changes": updates,
        "counts": rows,
        "english_peak_source_day": peak,
        "rejected_first_reason": rejected,
        "profiles": results,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--fetch", action="store_true", required=True, help="Fetch ~641 MB of public data"
    )
    args = parser.parse_args()
    with StudyLog("history_audit", vars(args), enabled=__name__ == "__main__") as log:
        log.result = _execute(log=log)


def _execute(*, log=None):
    WORK.mkdir(exist_ok=True, parents=True)
    with tempfile.TemporaryDirectory(dir=WORK) as home:
        report = audit(Path(home))
        if log is not None:
            log.result = report
    REPORT.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return report


if __name__ == "__main__":
    main()
