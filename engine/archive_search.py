"""Search published editions locally, including eligible articles that never became clues."""

from __future__ import annotations

import threading

from .library import TOPICS


def _span(field, text, folded, first, size):
    """Translate a case-insensitive match to code points in the original publisher text."""
    end = first + size
    if len(folded) != len(text):
        # Example: a query for STRASSE matches Straße. Highlight the full source
        # character even if a query touches only part of its case-folded spelling.
        offset = 0
        start = None
        for i, character in enumerate(text):
            offset += len(character.casefold())
            if start is None and offset > first:
                start = i
            if offset >= end:
                return {"field": field, "start": start, "end": i + 1}
        raise ValueError("The folded search term has no source span")
    return {"field": field, "start": first, "end": end}


def _context(row, term):
    if not term:
        return row["summary"]
    story = row["story"]
    for field in ("title", "body"):
        folded = row[field]
        start = folded.find(term)
        if start < 0:
            continue
        text = story[field]
        mark = _span(field, text, folded, start, len(term))
        item = {**row["summary"], "match": mark}
        if field == "body":
            left, right = max(0, mark["start"] - 65), min(len(text), mark["end"] + 90)
            item["snippet"] = (
                ("…" if left else "") + text[left:right] + ("…" if right < len(text) else "")
            )
        return item
    return None


def reading_ids(book, manifest):
    """Validate a saved reading list before filtering either a single date or the archive."""
    if not isinstance(manifest, dict):
        raise ValueError("The run lacks a reading list for this date")
    ids = set(manifest["article_ids"])
    if (
        manifest["date"] != book.summary["date"]
        or manifest["edition_digest"] != book.summary["digest"]
        or manifest["bank_digest"] != book.summary["bank_digest"]
        or len(ids) != len(manifest["article_ids"])
        or not ids.issubset(book.articles)
    ):
        raise ValueError("This reading list no longer matches its original edition")
    return ids


class Search:
    """Prepare each date on its first search. No background work, raw files or new downloads."""

    def __init__(self, read_day):
        self.read_day = read_day
        self._days = {}
        self._lock = threading.Lock()

    def _get(self, day):
        with self._lock:
            if day in self._days:
                return self._days[day]
            book = self.read_day(day)
            reports = []
            for key in book.titles:
                story = book.articles[key]
                reports.append(
                    {
                        "summary": {
                            **{k: story[k] for k in ("id", "topic", "title", "published_at", "section")},
                            "date": day,
                            "word_count": len(story["body"].split()),
                            "references": len(story["citations"]),
                            "candidates": len(book.by_story.get(key, ())),
                        },
                        "story": story,
                        "title": story["title"].casefold(),
                        "body": story["body"].casefold(),
                    }
                )
            answers = [
                (
                    {**item, "date": day},
                    [item["answer"].casefold(), *(v["clue"].casefold() for v in item["variants"])],
                )
                for _, item in sorted(book.answers.items())
            ]
            self._days[day] = (book, reports, answers)
            return self._days[day]

    def query(self, days, *, mode="reports", term="", topic="all", manifests=None, offset=0, limit=25):
        if mode not in ("reports", "words") or topic not in ("all", *TOPICS):
            raise ValueError("Choose articles or clues and an existing topic")
        if (
            type(term) is not str
            or len(term) > 120
            or not (0 <= offset <= 100_000 and 1 <= limit <= 100)
        ):
            raise ValueError("Invalid archive query or page")
        if manifests is not None:
            if not manifests or not set(manifests).issubset(days):
                raise ValueError("The run has no matching reading list in this library")
            days = manifests
        q = term.casefold().strip()
        counts = dict.fromkeys(TOPICS, 0)
        dates = dict.fromkeys(sorted(days, reverse=True), 0)
        results = []
        total = 0
        for day in dates:
            book, reports, answers = self._get(day)
            ids = reading_ids(book, manifests[day]) if manifests is not None else None
            if mode == "reports":
                matches = (
                    _context(row, q) for row in reports if ids is None or row["story"]["id"] in ids
                )
            else:
                matches = (
                    answer
                    for answer, strings in answers
                    if (ids is None or answer["article_id"] in ids)
                    and (not q or any(q in field for field in strings))
                )
            for item in matches:
                if item is None:
                    continue
                counts[item["topic"]] += 1
                if topic != "all" and topic != item["topic"]:
                    continue
                if offset <= total < offset + limit:
                    results.append(item)
                dates[day] += 1
                total += 1
        return {"items": results, "total": total, "offset": offset, "counts": counts, "dates": dates}
