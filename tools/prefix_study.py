"""Build grids from early-day practice news, without ever selecting or playing a puzzle."""

from __future__ import annotations

import argparse
import json
from collections import Counter
from datetime import datetime
from time import perf_counter

from creator import bank, syntax, validation
from engine.edition import Edition
from engine.library import LAYOUT_SEED, LAYOUTS, SEARCH_NODES
from news import edition
from news.acquire import IST, save
from news.topics import CORE
from tools.benchmark_study import StudyLog

DAYS = tuple(f"2026-12-{number}" for number in range(11, 21))
CUTS = ("04:00", "04:30", "04:45", "04:50", "05:00", "05:15", "05:30", "07:00")
REPORT = edition.ROOT / "docs" / "build" / "prefix_counts.json"
SETTINGS = {
    "layout_limit": LAYOUTS,
    "layout_seed": LAYOUT_SEED,
    "max_nodes": SEARCH_NODES,
    "budget": "full",
}


def _available_at(article: dict, day: str) -> datetime:
    for field in ("published_at", "updated_at"):
        edition.same_day(article[field], day)
    published, updated = (
        datetime.fromisoformat(article[key]).astimezone(IST) for key in ("published_at", "updated_at")
    )
    if updated < published:
        raise ValueError("Revision precedes publication")
    return updated


def _project(pack, analysis, rows):
    """Build ephemeral inputs. Never read or edit the original day's full clue bank."""
    sub = {"date": pack["date"], "articles": rows}
    sub["digest"] = edition.digest(sub)
    partial = {k: analysis[k] for k in ("format", "date", "parser")}
    partial["edition_digest"] = sub["digest"]
    partial["syntax"] = {r["id"]: analysis["syntax"][r["id"]] for r in rows if r["topic"] in CORE}
    partial["digest"] = edition.digest(partial)
    syntax.verify(sub, partial)
    clues = bank.compile_bank(sub, partial)
    bank.verify(sub, clues)
    return sub, clues


def _by_topic(items, topics):
    counts = Counter(item["topic"] for item in items)
    return {name: counts[name] for name in topics}


def _measure(pack, clues) -> dict:
    articles, candidates = pack["articles"], clues["candidates"]
    events = {item["event_id"] for item in candidates}
    defined = {
        item["event_id"]
        for item in candidates
        if any("___" not in variant["clue"] for variant in item["variants"])
    }
    # Every entry needs its own event, so at most len(defined) can avoid a blank.
    lower_bound = max(0, validation.WORD_COUNT - len(defined))
    result = {
        "articles": len(articles),
        "article_topics": _by_topic(articles, (*CORE, "other")),
        "answers": len(candidates),
        "answer_topics": _by_topic(candidates, CORE),
        "events": len(events),
        "event_topics": {
            topic: len({item["event_id"] for item in candidates if item["topic"] == topic})
            for topic in CORE
        },
        "events_with_definition": len(defined),
        "gaps_forced_by_events": lower_bound if len(events) >= validation.WORD_COUNT else None,
    }
    try:
        built = Edition(pack, clues, **SETTINGS)
    except ValueError as error:
        if not str(error).startswith("No valid layout for "):
            raise
        if not articles:
            reason = "no_articles"
        elif len(events) < validation.WORD_COUNT:
            reason = "too_few_events"
        elif sum(bool(count) for count in result["answer_topics"].values()) < 2:
            reason = "too_few_topics"
        else:
            reason = "no_eligible_layout_found"
        return {**result, "status": "no_grid", "reason": reason, "grids": 0, "combinations": 0}

    manifest = built.manifest
    fallback = manifest.get("fallback", {})
    tier = fallback.get("tier", {})
    topics = len(CORE) - tier.get("missing_topics", 0)
    cap = tier.get("gap_limit", 2)
    nodes = fallback.get("total_nodes", manifest["layout"]["nodes"])
    if nodes > SEARCH_NODES or len(articles) != len(manifest["article_ids"]) or cap < lower_bound:
        raise ValueError("Construction settings or eligibility disagree with the projection")
    return {
        **result,
        "status": "relaxed" if topics < len(CORE) or cap > 2 else "clean",
        "reason": fallback.get("reason"),
        "core_topics_on_grid": topics,
        "gap_cap": cap,
        "nonheadline_gaps_required": tier.get("detail_gaps"),
        "grids": manifest["pool"]["layout_count"],
        "combinations": manifest["pool"]["combination_count"],
        "nodes": nodes,
    }


def measure_day(day: str) -> dict:
    if day not in DAYS:
        raise ValueError("Use practice dates only")
    pack = edition.load(day)
    analysis = syntax.load(pack)
    rows = [(_available_at(a, day), a) for a in pack["articles"]]
    cases = []
    for cutoff in CUTS:
        end = datetime.fromisoformat(f"{day}T{cutoff}").replace(tzinfo=IST)
        eligible = [a for stamp, a in rows if stamp < end]
        # Nested time windows with equal length have exactly the same articles.
        if cases and cases[-1]["articles"] == len(eligible):
            cases[-1]["before_ist"].append(cutoff)
            continue
        case = _measure(*_project(pack, analysis, eligible))
        cases.append({"before_ist": [cutoff], **case})
    return {
        "date": day,
        "edition_digest": pack["digest"],
        "syntax_digest": analysis["digest"],
        "first_revision_ist": min(stamp for stamp, _ in rows).isoformat(),
        "cases": cases,
    }


def summarize(days):
    for day in days:
        stamps = [stamp for case in day["cases"] for stamp in case["before_ist"]]
        if tuple(stamps) != CUTS:
            raise ValueError("A cutoff is missing, duplicated or out of order")
    totals = {}
    for cutoff in CUTS:
        cases = [case for day in days for case in day["cases"] if cutoff in case["before_ist"]]
        counts = Counter(case["status"] for case in cases)
        totals[cutoff] = {
            **{key: counts[key] for key in ("clean", "relaxed", "no_grid")},
            "with_news": sum(bool(case["articles"]) for case in cases),
            "two_topics": sum(case.get("core_topics_on_grid") == 2 for case in cases),
            "more_than_two_gaps": sum(case.get("gap_cap", 0) > 2 for case in cases),
        }
    return totals


def study(progress=print) -> dict:
    days = []
    for day in DAYS:
        row = measure_day(day)
        days.append(row)
        progress(f"{day}   {len(row['cases'])} distinct news subsets")
    return {"settings": dict(SETTINGS), "totals": summarize(days), "days": days}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group()
    action.add_argument("--write", action="store_true", help="update the public aggregate report")
    action.add_argument("--check", action="store_true", help="compare with the published counts")
    args = parser.parse_args()
    with StudyLog("prefix_study", vars(args), enabled=__name__ == "__main__") as log:
        log.result = _execute(args, log=log)


def _execute(args, *, log=None):
    start = perf_counter()
    report = study()
    if log is not None:
        log.result = report
    for cutoff, counts in report["totals"].items():
        print(cutoff, counts)
    data = (
        json.dumps(report, sort_keys=True, indent=2, ensure_ascii=False, allow_nan=False).encode()
        + b"\n"
    )
    if args.write:
        save(REPORT, data)
    if args.check and data != REPORT.read_bytes().replace(b"\r\n", b"\n"):
        raise SystemExit(f"Reconstructed counts differ from {REPORT.name}")
    print(f"{len(CUTS) * len(DAYS)} date/time cases in {perf_counter() - start:.2f} seconds")
    return report


if __name__ == "__main__":
    main()
