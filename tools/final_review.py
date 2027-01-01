"""Mask, record and check two independent editorial readings of the sealed final clues."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from engine import delivery
from engine.library import ROOT, Library
from news.acquire import canonical
from news.edition import digest
from tools.benchmark_study import StudyLog

REPORT = ROOT / "docs" / "build" / "final_marks.json"
FLAGS = ("-", "R", "S", "RS")
REVIEWERS = ("A", "B")


def evidence(library, finals):
    """Retain links to the precise story spans. Never call the creator or the players."""
    rows = []
    for pos, result in enumerate(finals["rounds"], 1):
        puzzle = result["puzzle"]
        date = puzzle["news_date"]
        board = puzzle["puzzle_id"]
        if board != f"final-{pos}" or len(puzzle["words"]) != 8:
            raise ValueError("Expected all eight clues on each final board in order")
        choice = result["choice"]
        details = library.day(date).evidence(choice)
        slots = {word["id"]: word for word in choice["words"]}
        for word in puzzle["words"]:
            slot = slots[word["id"]]
            variant = details[word["id"]]["variants"][slot["variant_index"]]
            if variant["clue"] != word["clue"] or word["answer"] != slot["answer"]:
                raise ValueError("A final answer or clue differs from the saved choice")
            rows.append(
                {
                    "date": date,
                    "letters": len(word["answer"]),
                    "clue": word["clue"],
                    "puzzle": board,
                    "id": word["id"],
                    "answer": word["answer"],
                    "topic": word["topic"],
                    "article": slot["article_id"],
                    "url": word["source"]["url"],
                    "span": variant["evidence"],
                    "excerpt_digest": digest(variant["excerpt"]),
                    "excerpt": variant["excerpt"],
                }
            )
    if len(rows) != 24 or len({(row["puzzle"], row["id"]) for row in rows}) != len(rows):
        raise ValueError("Expected all 24 final entries exactly once")
    rows.sort(key=lambda row: digest(mask(row)))
    return [{"item": i, **row} for i, row in enumerate(rows, 1)]


def mask(row):
    return {k: row[k] for k in ("date", "letters", "clue")}


def packet(rows):
    return [{"item": row["item"], **mask(row)} for row in rows]


def compile_review(rows, finals_digest, reviews):
    """Each reviewer rates the packet alone. Keep disagreements in the report."""
    if set(reviews) != set(REVIEWERS):
        raise ValueError("Expected both reviewers")
    flags = {}
    totals = {}
    for name, sheet in reviews.items():
        if not isinstance(sheet, list) or len(sheet) != len(rows):
            raise ValueError("One rating per item is required")
        for pos, mark in enumerate(sheet, 1):
            if (
                not isinstance(mark, dict)
                or set(mark) != {"item", "flag", "note"}
                or type(mark["item"]) is not int
                or mark["item"] != pos
                or mark["flag"] not in FLAGS
                or not isinstance(mark["note"], str)
                or len(mark["note"]) > 350
                or (mark["flag"] != "-" and not mark["note"].strip())
            ):
                raise ValueError(f"Invalid review {name} at item {pos}")
        values = [item["flag"] for item in sheet]
        flags[name] = values
        totals[name] = {flag: values.count(flag) for flag in FLAGS}

    pairs = list(zip(flags["A"], flags["B"], strict=True))
    joint = [a == b == "-" for a, b in pairs]
    totals.update(
        items=len(rows),
        both_clear=sum(joint),
        one_flagged=sum((a == "-") != (b == "-") for a, b in pairs),
        both_flagged=sum(a != "-" and b != "-" for a, b in pairs),
        exact_agreement=sum(a == b for a, b in pairs),
        clear_by_board={
            board: sum(ok for row, ok in zip(rows, joint, strict=True) if row["puzzle"] == board)
            for board in sorted({row["puzzle"] for row in rows})
        },
    )
    return {
        "finals_digest": finals_digest,
        "packet_digest": digest(packet(rows)),
        "review_digests": {name: digest(sheet) for name, sheet in reviews.items()},
        "flags": flags,
        "totals": totals,
        "items": [{k: v for k, v in row.items() if k != "excerpt"} for row in rows],
        "reviews": reviews,
    }


def record(rows, finals_digest, folder, log, path=REPORT):
    if folder:
        if canonical(json.loads((folder / "packet.json").read_bytes())) != canonical(packet(rows)):
            raise ValueError("The rated packet differs from the final clues")
        reviews = {name: json.loads((folder / f"{name}.json").read_bytes()) for name in REVIEWERS}
    else:
        saved = json.loads(path.read_bytes())
        reviews = saved["reviews"]
    report = compile_review(rows, finals_digest, reviews)
    log.result = report
    if folder:
        delivery.write(path, delivery.pretty(report))
    elif canonical(saved) != canonical(report):
        raise ValueError("Published review differs from the final clues or ratings")
    return report["totals"]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--packet", action="store_true", help="emit only the masked items as JSON")
    mode.add_argument(
        "--write", type=Path, metavar="FOLDER", help="combine packet.json, A.json and B.json"
    )
    mode.add_argument("--check", action="store_true", help="verify final sources, ratings and counts")
    parser.add_argument(
        "--reveal", action="store_true", help="show the linked passages after verification"
    )
    args = parser.parse_args(argv)
    if args.reveal and not args.check:
        parser.error("--reveal requires --check")
    library = Library()
    training, finals = delivery.originals(library)
    delivery.compare_files(training, finals)
    rows = evidence(library, finals)
    if args.packet:
        sys.stdout.buffer.write(delivery.pretty(packet(rows)))
        return
    options = {**vars(args), "write": bool(args.write)}
    with StudyLog("final_review", options, enabled=__name__ == "__main__") as log:
        totals = record(rows, finals["digest"], args.write, log)
        sys.stdout.buffer.write(delivery.pretty(rows if args.reveal else totals))


if __name__ == "__main__":
    main()
