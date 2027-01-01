"""Measure story and answer reuse after the final decisions and both first readings."""

from __future__ import annotations

import argparse
import json
import re
from collections import Counter

from creator import policy
from engine import delivery, transfer
from engine.library import AUDIT, DEVELOPMENT, ROOT, TRAINING, Library, group
from news.acquire import canonical
from news.edition import digest
from tools import final_review
from tools.benchmark_study import StudyLog

DOCS = ROOT / "docs" / "build"
REPORT = DOCS / "source_audit.json"
GROUPS = ("training", "practice", "audit", "extra", "finals")
LABEL = {
    "training": "Training",
    "practice": "Practice",
    "audit": "Follow-up",
    "extra": "Two extra dates",
    "finals": "Other final dates",
}


def _tokens(text):
    return tuple(re.findall(r"[^\W_]+", text.casefold()))


def _grams(tokens):
    return {tokens[i : i + 5] for i in range(len(tokens) - 4)}


def _same_state(training, finals):
    checkpoint = training["frozen_state"]
    policy.rates(checkpoint)
    if (
        checkpoint["round"] != 5
        or training["digest"] != finals["training_digest"]
        or checkpoint != finals["initial_state"]
        or checkpoint != finals["frozen_state"]
        or any(
            canonical(s) != canonical(checkpoint)
            for row in finals["rounds"]
            for s in (row["state_before"], row["state_after"], row["choice"]["selection"]["state"])
        )
    ):
        raise ValueError("Every final must use the same five-update checkpoint")
    return checkpoint


def _entry(row, word, article):
    """Check the selected source and the exact stored evidence, down to the character span."""
    source = {k: article[k] for k in ("url", "title", "published_date")}
    mark = row["span"]
    if (
        word["source"] != source
        or article["published_date"] != row["date"]
        or article["url"] != row["url"]
        or article["id"] != row["article"]
        or word["topic"] != row["topic"]
        or row["topic"] != article["topic"]
        or row["id"] != word["id"]
        or row["clue"] != word["clue"]
        or row["answer"] != word["answer"]
        or mark["field"] not in ("title", "body")
        or type(mark["start"]) is not int
        or type(mark["end"]) is not int
        or not 0 <= mark["start"] < mark["end"] <= len(article[mark["field"]])
        or article[mark["field"]][mark["start"] : mark["end"]] != row["excerpt"]
        or digest(row["excerpt"]) != row["excerpt_digest"]
    ):
        raise ValueError("Final entry differs from its credited article or marked passage")
    return {k: row[k] for k in ("puzzle", "id", "date", "article", "url", "answer", "topic", "clue")}


def _compare(entries, books, training_words):
    """One pass over included articles. Only the 24 target sets remain in memory."""
    trained = {w["answer"] for w in training_words}
    trained_clues = {_tokens(w["clue"]) for w in training_words}
    final_counts = Counter(row["answer"] for row in entries)
    final_clues = Counter(_tokens(row["clue"]) for row in entries)
    results, targets = [], []
    for row in entries:
        original = books[row["date"]].articles[row["article"]]
        title, body = (_tokens(original[k]) for k in ("title", "body"))
        targets.append((title, body, _grams(body)))
        comparisons = {
            key: {
                "articles": 0,
                "url": 0,
                "title": 0,
                "body": 0,
                "close": 0,
                "nearest": None,
                "matches": [],
            }
            for key in GROUPS
        }
        results.append(
            {
                **row,
                "training_answer": row["answer"] in trained,
                "training_clue": _tokens(row["clue"]) in trained_clues,
                "repeated_answer": final_counts[row["answer"]] > 1,
                "repeated_clue": final_clues[_tokens(row["clue"])] > 1,
                "comparisons": comparisons,
            }
        )
    for day, book in sorted(books.items()):
        key = group(day)
        for aid, article in sorted(book.articles.items()):
            title, body = (_tokens(article[k]) for k in ("title", "body"))
            grams = _grams(body)
            for entry, (goal_title, goal_body, goal_grams) in zip(results, targets, strict=True):
                if day == entry["date"]:
                    continue
                match = entry["comparisons"][key]
                match["articles"] += 1
                criteria = []
                if article["url"] == entry["url"]:
                    criteria.append("url")
                if title and title == goal_title:
                    criteria.append("title")
                if body and body == goal_body:
                    criteria.append("body")
                item = {"date": day, "article": aid}
                if grams and goal_grams:
                    shared = len(grams & goal_grams)
                    union = len(grams) + len(goal_grams) - shared
                    item.update(shared=shared, union=union)
                    if 5 * shared >= 4 * union:
                        criteria.append("close")
                    prior = match["nearest"]
                    # Strict comparison keeps the first date and article ID on exact ties.
                    if prior is None or prior["shared"] * union < shared * prior["union"]:
                        match["nearest"] = item
                if criteria:
                    match["matches"].append({**item, "criteria": criteria})
                    for name in criteria:
                        match[name] += 1
    totals = {
        key: sum(entry[key] for entry in results)
        for key in ("training_answer", "training_clue", "repeated_answer", "repeated_clue")
    }
    totals["entries"] = len(entries)
    totals["training_slots"] = len(training_words)
    totals["distinct_training_answers"] = len(trained)
    totals["distinct_final_answers"] = len(final_counts)
    totals["comparisons"] = {}
    for key in GROUPS:
        rows = [entry["comparisons"][key] for entry in results]
        totals["comparisons"][key] = {
            "pairs": sum(row["articles"] for row in rows),
            **{k: sum(row[k] > 0 for row in rows) for k in ("url", "title", "body", "close")},
        }
    return results, totals


def _build(training, finals, rows, books):
    state = _same_state(training, finals)
    days = {*DEVELOPMENT, *TRAINING, *AUDIT, *transfer.DAYS, *finals["days"]}
    if set(books) != days or len(days) != 22:
        raise ValueError("Use all 22 published editions, including both additional dates")
    for day, book in books.items():
        if book.summary["date"] != day:
            raise ValueError("Mismatched publication date")
    previous = [word for row in training["rounds"] for word in row["puzzle"]["words"]]
    evidence = {(r["puzzle"], r["id"]): r for r in rows}
    entries = []
    for result in finals["rounds"]:
        puzzle = result["puzzle"]
        day = puzzle["news_date"]
        for word in puzzle["words"]:
            row = evidence[puzzle["puzzle_id"], word["id"]]
            if row["date"] != day:
                raise ValueError("The final did not use its own news date")
            entries.append(_entry(row, word, books[day].articles[row["article"]]))
    if (
        len(previous) != 40
        or len(entries) != 24
        or len(rows) != 24
        or len(evidence) != 24
        or len({(r["puzzle"], r["id"]) for r in entries}) != 24
    ):
        raise ValueError("Expected all selected training and final slots")
    matches, totals = _compare(entries, books, previous)
    inventory = {
        day: {
            "group": group(day),
            **{
                k: book.summary[k]
                for k in ("index_count", "articles", "words", "digest", "analysis_digest", "bank_digest")
            },
            "coverage_through": book.pack.get("coverage_through"),
        }
        for day, book in sorted(books.items())
    }
    totals["inventory"] = {
        key: {
            field: sum(row[field] for row in inventory.values() if row["group"] == key)
            for field in ("index_count", "articles", "words")
        }
        for key in GROUPS
    }
    report = {
        "training_digest": training["digest"],
        "finals_digest": finals["digest"],
        "state": state,
        "inventory": inventory,
        "totals": totals,
        "entries": matches,
    }
    return {**report, "digest": digest(report)}


def _ratio(item):
    if item is None:
        return "—"
    fraction = item["shared"] / item["union"]
    return f"{fraction:.2%}" if not fraction or fraction >= 0.0001 else "<0.01%"


def _format_entry(row):
    labels = []
    for key, name in (
        ("training_answer", "training answer"),
        ("training_clue", "training clue"),
        ("repeated_answer", "another final answer"),
        ("repeated_clue", "another final clue"),
    ):
        if row[key]:
            labels.append(name)
    label = ", ".join(labels) or "—"
    likely = [_ratio(row["comparisons"][key]["nearest"]) for key in GROUPS]
    return (
        f"| {row['puzzle']} · {row['id']} | [{row['answer']}]({row['url']}) "
        f"| {row['topic'].replace('_', ' ')} | {label} | " + " | ".join(likely) + " |"
    )


def markdown(report):
    t = report["totals"]
    state = report["state"]
    summaries = []
    for key in GROUPS:
        scope = t["comparisons"][key]
        summaries.append(
            f"| {LABEL[key]} | {scope['pairs']:,} | {scope['url']} | {scope['title']} | "
            f"{scope['body']} | {scope['close']} |"
        )
    editions = []
    for day, item in report["inventory"].items():
        cutoff = item["coverage_through"] or "Closed date"
        label = LABEL[item["group"]] if item["group"] != "finals" else "Final"
        editions.append(
            f"| {day} | {label} | {item['index_count']:,} | {item['articles']:,} | "
            f"{item['words']:,} | {cutoff} |"
        )
    return "\n".join(
        [
            "# Which stories and answers recur?",
            "",
            "This check uses all 24 final entries after the [masked readings](final_marks.json). "
            "It follows the [source comparison plan](source_plan.md). Open an answer below to read its source.",
            "",
            f"The 40 training slots used {t['distinct_training_answers']} distinct answers. The finals "
            f"used {t['distinct_final_answers']}. Of 24 final entries, **{t['training_answer']} repeated "
            f"a selected training answer** and {t['training_clue']} repeated a training clue. "
            f"Within the finals, {t['repeated_answer']} entries shared an answer with another final "
            f"and {t['repeated_clue']} shared a clue.",
            "",
            f"Every final puzzle starts from the same checkpoint after round {state['round']}. "
            "The verified state holds that round number and five hit and miss pairs. It holds no words, "
            "article IDs, previous grids or player transcripts. The player starts fresh each time. "
            "Recurring names and developments can still make days similar.",
            "",
            "## Text matches across dates",
            "",
            "Each pair compares one final entry with one story from another date. "
            "Each other column counts the number of final entries with a match, at most once per group. "
            "An exact body can also meet the 80% threshold.",
            "",
            "| Compared with | Pairs | Same URL | Same title | Same body | At least 80% |",
            "| --- | ---: | ---: | ---: | ---: | ---: |",
            *summaries,
            "",
            "For each final article, the last five columns give the highest share of distinct five-word "
            "sequences in common with any article in that group. The denominator is the union of both sets. "
            "The repeat column names repeated answers or clue text. Training refers to selected learning puzzles only.",
            "",
            "| Entry | Source | Topic | Repeats | Training | Practice | Follow-up | Extra | Other finals |",
            "| --- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: |",
            *[_format_entry(r) for r in report["entries"]],
            "",
            "Low overlap cannot establish that two reports describe unrelated events. "
            "This test covers included text only. A person may recognize a name from another source.",
            "",
            "## Included editions",
            "",
            "| Date | Use | Indexed | Articles | Body words | Coverage through |",
            "| --- | --- | ---: | ---: | ---: | --- |",
            *editions,
            "",
            "Run `python -B -m tools.source_audit --check` to verify the marked passages, original "
            "states, comparisons and [complete counts](source_audit.json). The local News library "
            "exports the complete edition metadata and credits.",
            "",
        ]
    )


def _published():
    library = Library()
    training, finals = delivery.originals(library)
    delivery.compare_files(training, finals)
    rows = final_review.evidence(library, finals)
    marks = json.loads(final_review.REPORT.read_bytes())
    expected = final_review.compile_review(rows, finals["digest"], marks["reviews"])
    if canonical(marks) != canonical(expected):
        raise ValueError("The masked reviews do not match the released entries")
    publication = transfer.publication(library)
    if publication is None:
        raise ValueError("Publish both additional dates before comparing final sources")
    extra, _ = publication
    books = {d: src.day(d) for src in (library, extra) for d in src.days}
    return _build(training, finals, rows, books)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--write", action="store_true")
    mode.add_argument("--check", action="store_true")
    args = parser.parse_args(argv)
    with StudyLog("source_audit", vars(args), enabled=__name__ == "__main__") as log:
        result = _published()
        log.result = result
        text = markdown(result).encode()
        article = REPORT.with_suffix(".md")
        if args.write:
            delivery.write(REPORT, delivery.pretty(result))
            delivery.write(article, text)
        if (
            canonical(json.loads(REPORT.read_bytes())) != canonical(result)
            or article.read_bytes().replace(b"\r\n", b"\n") != text
        ):
            raise ValueError("The source audit differs from the original evidence")
        print("PASS", result["digest"])


if __name__ == "__main__":
    main()
