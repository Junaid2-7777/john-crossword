"""Verify both practice clue sheets, their blind ratings and the published count tables."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from news.edition import digest, load
from tools.benchmark_study import StudyLog

DOCS = Path(__file__).resolve().parents[1] / "docs" / "build"
PACKET = "032a48ce435754a21daa03b4b9b58265ac62f1f0d1c6ad9de64a8e0b95b03e29"
READERS = {
    "A": "f7e12dcfde3510b770585d0d6c060f55a2594bf8177f5b8a9339b234f2c503e6",
    "B": "c871185309b0b42b257398a3dc39e81d8d804b6273ca3d42b191d96a2d473671",
}
# Masked first, then the full record with source text restored from the reading edition.
SHEETS = {
    "original": (
        "94205c081e8dc0cc796aa1d456140877214659f7328f87237f5d25dfb40bcbf2",
        "b5cfc32ef5f9ec0292bf9208d1e6e16728f2e5bd07853a349fc0f41dc5a6e11e",
    ),
    "revision": (
        "e07316a4d0c16a254152314ec67292e603b4f8f036898d838bd9af6667b688c4",
        "42e68061e3c686f9b0a7fb9b759f71a3d938b6d085e0f8b377fa995e7087c429",
    ),
}


def verify_packet(items):
    packet = [{k: row[k] for k in ("item", "date", "letters", "clue")} for row in items]
    if digest(packet) != PACKET:
        raise ValueError("Changed blind packet")
    for reader, expected in READERS.items():
        marks = [{"item": row["item"], **row[reader]} for row in items]
        if digest(marks) != expected:
            raise ValueError(f"Changed ratings from reader {reader}")


def verify_sheets(data, *, library=None):
    items = data["items"]
    verify_packet(items)
    # Only dates in the verified blind packet can be opened.
    articles = {
        day: library.day(day).articles
        if library is not None
        else {article["id"]: article for article in load(day)["articles"]}
        for day in sorted({row["date"] for row in items})
    }
    for label, (masked, revealed) in SHEETS.items():
        rows = sorted((r for r in items if label in r), key=lambda r: r[label]["order"])
        sheet = []
        for pos, row in enumerate(rows, 1):
            slot = row[label]
            if slot["order"] != pos:
                raise ValueError(f"Invalid {label} slot order")
            article = articles[row["date"]][slot["article_id"]]
            span = slot["span"]
            excerpt = article[span["field"]][span["start"] : span["end"]]
            sheet.append(
                {
                    **{k: row[k] for k in ("date", "letters", "clue")},
                    **{k: slot[k] for k in ("id", "answer", "article_id", "url", "span", "rule")},
                    **data["boards"][label][row["date"]],
                    "excerpt": excerpt,
                }
            )
        blind = [{k: row[k] for k in ("date", "id", "letters", "clue")} for row in sheet]
        if digest(blind) != masked:
            raise ValueError(f"Changed {label} masked sheet")
        if digest(sheet) != revealed:
            raise ValueError(f"Changed {label} evidence")
    return articles


def clear(rows):
    return sum(row["A"]["flag"] == row["B"]["flag"] == "-" for row in rows)


def counts(rows):
    pairs = [(r["A"]["flag"], r["B"]["flag"]) for r in rows]
    category = []
    for flags in zip(*pairs, strict=True):
        category.append(
            [
                sum("R" in v for v in flags),
                sum("S" in v for v in flags),
                flags.count("RS"),
                len(flags) - flags.count("-"),
                flags.count("-"),
            ]
        )
    neither = clear(rows)
    either_one = sum((a == "-") != (b == "-") for a, b in pairs)
    agreement = [
        neither,
        either_one,
        len(pairs) - neither - either_one,
        sum(("R" in a) == ("R" in b) for a, b in pairs),
        sum(("S" in a) == ("S" in b) for a, b in pairs),
        sum(a == b for a, b in pairs),
    ]
    return [f"{a}/{b}" for a, b in zip(*category, strict=True)], agreement


def answer_table(old, new):
    def by_answer(rows, label):
        return {(r["date"], r[label]["answer"]): r for r in rows}

    before, after = by_answer(old, "original"), by_answer(new, "revision")
    if len(before) != len(old) or len(after) != len(new):
        raise ValueError("Repeated answer within a puzzle")
    common = before.keys() & after.keys()
    if any(before[k]["original"]["article_id"] != after[k]["revision"]["article_id"] for k in common):
        raise ValueError("Dated answer came from a different article")
    unchanged = {k for k in common if before[k]["item"] == after[k]["item"]}
    lines = [
        "| Dated answers | N per sheet | Original clear | Revised clear |",
        "| --- | ---: | ---: | ---: |",
    ]
    for label, keys in (
        ("Same wording", unchanged),
        ("New wording", common - unchanged),
        ("One sheet only", before.keys() ^ after.keys()),
    ):
        first = [before[k] for k in keys & before.keys()]
        second = [after[k] for k in keys & after.keys()]
        lines.append(f"| {label} | {len(first)} | {clear(first)} | {clear(second)} |")
    return "\n".join(lines)


def tables(items):
    old = [r for r in items if "original" in r]
    new = [r for r in items if "revision" in r]
    groups = [
        ("Original", old),
        ("Revised", new),
        ("Shared", [r for r in old if "revision" in r]),
        ("Original only", [r for r in old if "revision" not in r]),
        ("Revised only", [r for r in new if "original" not in r]),
        ("Distinct items", items),
    ]
    output = []
    for index, labels in enumerate(
        (
            ["R", "S", "RS", "Any", "Clear"],
            ["Neither", "One", "Both", "R agreed", "S agreed", "Exact"],
        )
    ):
        lines = ["| Set | N | " + " | ".join(labels) + " |", "| --- |" + " ---: |" * (len(labels) + 1)]
        for name, group in groups:
            values = counts(group)[index]
            lines.append(f"| {name} | {len(group)} | " + " | ".join(map(str, values)) + " |")
        output.append("\n".join(lines))
    return [*output, answer_table(old, new)]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Also compare the tables with the report")
    args = parser.parse_args()
    with StudyLog("wording_review", vars(args), enabled=__name__ == "__main__") as log:
        log.result = _execute(args, log=log)


def _execute(args, *, log=None):
    data = json.loads((DOCS / "review_marks.json").read_text(encoding="utf-8"))
    verify_sheets(data)
    output = tables(data["items"])

    def scores(rows):
        return {"count": len(rows), "both_clear": clear(rows)}

    items = data["items"]
    result = {
        "packet_digest": PACKET,
        "tables_digest": digest(output),
        "original": scores([row for row in items if "original" in row]),
        "revision": scores([row for row in items if "revision" in row]),
        "distinct": scores(items),
    }
    if log is not None:
        log.result = result
    if args.check:
        report = (DOCS / "wording_review.md").read_text(encoding="utf-8")
        if not all(table in report for table in output):
            raise ValueError("Published review totals differ")
    sys.stdout.buffer.write(("\n\n".join(output) + "\n").encode("utf-8"))
    return result


if __name__ == "__main__":
    main()
