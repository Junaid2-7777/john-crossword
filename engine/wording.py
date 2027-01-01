"""Present recorded first reads. No model, generator, solver or live scoring is involved."""

from __future__ import annotations

from contextlib import suppress

from news.acquire import canonical

from . import studies
from .library import DEVELOPMENT

_PUBLIC = ("item", "date", "letters", "clue")


def available(library, experiments):
    """Advertise the installed sheets without opening ten full editions for the scores tab."""
    from tools import wording_review

    if not any(row["kind"] == "suite" for row in experiments):
        return False
    try:
        if not set(DEVELOPMENT).issubset(library.days):
            return False
        wording_review.verify_packet(studies._read(library, "review_marks.json")["items"])
    except studies.INVALID:
        return False
    return True


def _practice(library):
    from tools import wording_review

    saved = studies._read(library, "review_marks.json")
    articles = wording_review.verify_sheets(saved, library=library)

    def entry(row, slot):
        article = articles[row["date"]][slot["article_id"]]
        span = slot["span"]
        if slot["url"] != article["url"] or article["published_date"] != row["date"]:
            raise ValueError("Changed practice source")
        return {
            **{key: row[key] for key in _PUBLIC},
            **{key: slot[key] for key in ("id", "answer", "url")},
            "article": slot["article_id"],
            "topic": article["topic"],
            "excerpt": article[span["field"]][span["start"] : span["end"]],
            **{r: {"flag": row[r]["flag"], "note": row[r]["reason"]} for r in ("A", "B")},
        }

    result = {}
    for name in wording_review.SHEETS:
        rows = sorted((r for r in saved["items"] if name in r), key=lambda r: r[name]["order"])
        result[name] = [entry(r, r[name]) for r in rows]
    return result


def _finals(library, store):
    from tools import final_review

    saved = studies._read(library, "final_marks.json")
    finals = store.get("ref-finals", detail=True)["report"]
    rows = final_review.evidence(library, finals)
    expected = final_review.compile_review(rows, finals["digest"], saved["reviews"])
    if canonical(expected) != canonical(saved):
        raise ValueError("The saved reviews do not match the published final puzzles")
    order = {
        (r["puzzle"]["news_date"], w["id"]): (i, j)
        for i, r in enumerate(finals["rounds"])
        for j, w in enumerate(r["puzzle"]["words"])
    }
    result = []
    for row in sorted(rows, key=lambda r: order[r["date"], r["id"]]):
        article = library.day(row["date"]).articles[row["article"]]
        if (
            article["url"] != row["url"]
            or article["published_date"] != row["date"]
            or article["topic"] != row["topic"]
        ):
            raise ValueError("Changed final source")
        keys = (*_PUBLIC, "id", "answer", "article", "url", "topic", "excerpt")
        item = {k: row[k] for k in keys}
        for name in final_review.REVIEWERS:
            mark = saved["reviews"][name][row["item"] - 1]
            item[name] = {k: mark[k] for k in ("flag", "note")}
        result.append(item)
    return result


def load(library, store, experiments):
    """Only attach a sheet to matching published results. Optional evidence fails closed."""
    if not any(row["kind"] == "suite" for row in experiments):
        return None
    try:
        view = _practice(library)
    except studies.INVALID:
        return None
    if any(r["id"] == "ref-finals" and r.get("receipt") for r in experiments):
        with suppress(*studies.INVALID):
            view["finals"] = _finals(library, store)
    return view
