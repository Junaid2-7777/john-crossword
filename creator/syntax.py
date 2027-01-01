"""Optional, single-process CPU analysis of the language in a dated edition.

The output contains offsets and syntactic labels, never clues, plays or
solutions. The application ships with these analyses so that constructing
from the news needs only the standard library.
"""

from __future__ import annotations

import argparse
import gzip
import json
import os
from collections import Counter
from pathlib import Path
from typing import NamedTuple

from news import edition
from news.acquire import canonical, save
from news.topics import CORE
from solver.reader import candidate_spans

PARSER = {"library": "spacy", "version": "3.8.21", "pipeline": "en_core_web_sm", "release": "3.8.0"}
ROOT = edition.ROOT / "data" / "syntax"
SCRATCH = edition.ROOT / ".work" / "syntax"


class Token(NamedTuple):
    text: str
    start: int  # character offset in the original field
    end: int
    tag: str
    dep: str
    head: int  # index within this clause
    entity: str
    lemma: str


class Sentence(NamedTuple):
    field: str
    source: str
    tokens: list[Token]

    def phrase(self, start: int, stop: int) -> str:
        if stop <= start:
            return ""
        return self.source[self.tokens[start].start : self.tokens[stop - 1].end]

    @property
    def text(self) -> str:
        return self.phrase(0, len(self.tokens))


def pipeline():
    # Keep preparation modest even if the host advertises many cores or a GPU.
    for variable in ("OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "OMP_NUM_THREADS", "BLIS_NUM_THREADS"):
        os.environ[variable] = "1"
    try:
        import spacy
    except ImportError as exc:
        raise RuntimeError("New-day analysis needs the optional parser. See docs/build/news.md") from exc
    spacy.require_cpu()
    nlp = spacy.load(PARSER["pipeline"])
    if spacy.__version__ != PARSER["version"] or nlp.meta["version"] != PARSER["release"]:
        raise ValueError("Use the pinned parser and English pipeline in docs/build/news.md")
    return nlp


def _record(doc, wanted: set[str], heading: bool) -> list:
    """Store only the syntax for sentences that could support a headline word."""
    rows = []
    for sent in doc.sents:
        words = [w for w in sent if not w.is_space]
        if not words or (not heading and not wanted.intersection(w.text.upper() for w in words)):
            continue
        ids = {word.i: i for i, word in enumerate(words)}
        if any(w.head.i not in ids for w in words):
            continue
        rows.append(
            [
                [
                    w.idx,
                    len(w),
                    w.tag_,
                    w.dep_,
                    ids[w.head.i],
                    w.ent_type_,
                    w.lemma_ if w.pos_ == "VERB" else "",
                ]
                for w in words
            ]
        )
    return rows


def parse(pack: dict, nlp) -> dict:
    def fields():
        for a in pack["articles"]:
            if a["topic"] not in CORE:
                continue
            wanted = {w for w, _, _ in candidate_spans(a["title"])}
            for field in ("title", "body"):
                yield a[field], (a["id"], field, wanted)

    records = {}
    for doc, (key, field, wanted) in nlp.pipe(fields(), as_tuples=True, n_process=1, batch_size=8):
        records.setdefault(key, {})[field] = _record(doc, wanted, field == "title")
    result = {
        "format": 1,
        "date": pack["date"],
        "edition_digest": pack["digest"],
        "parser": PARSER,
        "syntax": records,
    }
    result["digest"] = edition.digest(result)
    return result


def sentences(article: dict, analysis: dict):
    for field in ("title", "body"):
        rows = analysis["syntax"][article["id"]][field]
        text = article[field]
        for row in rows:
            tokens = [Token(text[i : i + n], i, i + n, *tags) for i, n, *tags in row]
            yield Sentence(field, text, tokens)


def verify(pack: dict, analysis: dict):
    if (
        analysis["format"] != 1
        or analysis["parser"] != PARSER
        or analysis["date"] != pack["date"]
        or analysis["edition_digest"] != pack["digest"]
    ):
        raise ValueError("Different news or parser in syntax file")
    if analysis["digest"] != edition.digest({k: v for k, v in analysis.items() if k != "digest"}):
        raise ValueError("Changed syntax content")
    expected = {a["id"]: a for a in pack["articles"] if a["topic"] in CORE}
    if set(analysis["syntax"]) != set(expected):
        raise ValueError("Wrong articles in syntax file")
    for key, article in expected.items():
        if set(analysis["syntax"][key]) != {"title", "body"}:
            raise ValueError("Missing text field")
        for field, rows in analysis["syntax"][key].items():
            cursor = 0
            for row in rows:
                for i, n, _, _, head, _, _ in row:
                    if not (cursor <= i < i + n <= len(article[field]) and 0 <= head < len(row)):
                        raise ValueError("Invalid syntax span")
                    cursor = i + n


def load(pack: dict, root: Path = ROOT) -> dict:
    path = root / (pack["date"] + ".json.gz")
    analysis = json.loads(gzip.decompress(path.read_bytes()))
    verify(pack, analysis)
    return analysis


def store(pack: dict, analysis: dict, root: Path = ROOT):
    verify(pack, analysis)
    path = root / (pack["date"] + ".json.gz")
    if path.exists() and load(pack, root)["digest"] != analysis["digest"]:
        raise FileExistsError(f"Refusing to replace sealed analysis at {path}")
    save(path, gzip.compress(canonical(analysis), compresslevel=7, mtime=0))


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("days", nargs="+")
    cli.add_argument("--raw", action="store_true", help="Use complete private archive and local scratch")
    args = cli.parse_args()
    nlp = None
    for day in args.days:
        pack = edition.build(day) if args.raw else edition.load(day)
        root = SCRATCH if args.raw else ROOT
        if (root / (day + ".json.gz")).exists():
            analysis = load(pack, root)
        else:
            nlp = nlp or pipeline()
            analysis = parse(pack, nlp)
            store(pack, analysis, root)
        counts = Counter(
            field for rec in analysis["syntax"].values() for field in rec for row in rec[field]
        )
        print(day, analysis["digest"][:12], len(analysis["syntax"]), dict(counts), flush=True)


if __name__ == "__main__":
    main()
