"""Print the ten fixed practice puzzles as clue sheets. Reveal sources only on request."""

from __future__ import annotations

import argparse
import re
import sys

from creator import bank
from engine import formal
from engine.edition import load
from engine.library import Day
from news.edition import digest
from tools.benchmark_study import StudyLog


def _block(start: int):
    if type(start) is not int or start not in (11, 16):
        raise ValueError("Only the two fixed practice blocks")
    books = [
        load(f"2026-12-{number}", budget="full", layout_seed=0) for number in range(start, start + 5)
    ]
    report = formal.train(books, seed=0, sample_size=None, isolated=False)
    for row, book in zip(report["rounds"], books, strict=True):
        choice = row["choice"]
        source = Day(book.pack, bank.load(book.pack))
        if source.bank["digest"] != book.manifest["bank_digest"]:
            raise ValueError("Changed bank during review")
        by_id = source.evidence(choice)
        for slot in choice["words"]:
            entry = by_id[slot["id"]]
            draft = entry["variants"][slot["variant_index"]]
            article = source.articles[entry["article_id"]]
            if article["published_date"] != row["date"] or not re.search(
                rf"\b{slot['answer']}\b", draft["excerpt"], re.I
            ):
                raise ValueError("Answer or date differs from the cited passage")
            yield {
                "date": row["date"],
                "id": slot["id"],
                "letters": len(slot["answer"]),
                "clue": slot["clue"],
                "answer": slot["answer"],
                "article_id": article["id"],
                "rule": draft["rule"],
                "span": draft["evidence"],
                "excerpt": draft["excerpt"],
                "url": article["url"],
                "choice_id": choice["id"],
                "bank_digest": source.bank["digest"],
            }


def sheet(*, reveal: bool = False):
    rows = [r for start in (11, 16) for r in _block(start)]
    if len({(r["date"], r["id"]) for r in rows}) != 80 or len(rows) != 80:
        raise ValueError("Expected 80 distinct dated slots")
    if reveal:
        return rows
    return [{k: r[k] for k in ("date", "id", "letters", "clue")} for r in rows]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reveal", action="store_true", help="Show answers and source excerpts")
    args = parser.parse_args()
    with StudyLog("editorial_review", vars(args), enabled=__name__ == "__main__") as log:
        log.result = _execute(args, log=log)


def _execute(args, *, log=None):
    rows = sheet(reveal=args.reveal)
    lines = [digest(rows)]
    result = {"sheet_digest": lines[0], "dates": len({r["date"] for r in rows}), "slots": len(rows)}
    if log is not None:
        log.result = result
    for row in rows:
        lines.append(f"{row['date']} {row['id']} ({row['letters']}) {row['clue']}")
        if "answer" in row:
            s = row["span"]
            lines.extend(
                (
                    f"  {row['answer']} | {row['rule']} | {row['article_id']} | "
                    f"{s['field']}[{s['start']}:{s['end']}]",
                    f"  {row['excerpt']}",
                    f"  {row['url']}",
                )
            )
    sys.stdout.buffer.write(("\n".join(lines) + "\n").encode("utf-8"))
    return result


if __name__ == "__main__":
    main()
