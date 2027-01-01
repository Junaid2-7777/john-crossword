"""Read-only, credited daily editions for both the CLI and local browser."""

from __future__ import annotations

import gzip
import hashlib
import json
import re
import threading
from collections import defaultdict
from datetime import date, timedelta
from functools import lru_cache
from pathlib import Path

from creator import bank, syntax
from news import edition as news
from news.topics import CORE, topic
from solver.referee import PERSONAS

from .edition import Edition

ROOT = news.ROOT
DATA = ROOT / "data"
DEVELOPMENT = tuple(f"2026-12-{n}" for n in range(11, 21))
TRAINING = tuple(f"2026-12-{n}" for n in range(21, 26))
AUDIT = ("2026-12-26", "2026-12-27")
FIRST_FINALS = ("2026-12-28", "2026-12-29")
ASSUMED_SEND = "2027-01-03"
BUDGETS = ("10", "100", "full")
TOPICS = (*CORE, "other")
LAYOUTS = 256
LAYOUT_SEED = 0
SEARCH_NODES = 50_000


def final_dates(send: str) -> tuple[str, str, str]:
    value = date.fromisoformat(send)
    day = (value - timedelta(days=1)).isoformat()
    if value.isoformat() != send or day <= FIRST_FINALS[-1]:
        raise ValueError("Supply an ISO submission day after the reserved test dates")
    return (*FIRST_FINALS, day)


def group(day: str) -> str:
    if day in DEVELOPMENT:
        return "practice"
    if day in TRAINING:
        return "training"
    if day in AUDIT:
        return "audit"
    if day in (*FIRST_FINALS, "2027-01-01", "2027-01-02"):
        return "finals"
    return "extra"


def code_manifest() -> dict:
    """Stable across LF and CRLF checkouts. Excludes UI, storage and wrapper scripts."""
    paths = [p for team in ("solver", "creator", "news") for p in (ROOT / team).glob("*.py")]
    paths.extend(
        ROOT / relative
        for relative in (
            "engine/edition.py",
            "engine/suite.py",
            "engine/formal.py",
            "engine/followup.py",
            "engine/proof.py",
            "engine/library.py",
            "init/check_puzzle.py",
        )
    )
    files = {
        p.relative_to(ROOT).as_posix(): hashlib.sha256(
            p.read_bytes().replace(b"\r\n", b"\n")
        ).hexdigest()
        for p in sorted(paths)
    }
    return {"files": files, "digest": news.digest(files)}


def excerpt(article: dict, variant: dict) -> dict:
    field = variant["evidence"]["field"]
    start, end = variant["evidence"]["start"], variant["evidence"]["end"]
    return {
        **variant,
        "excerpt": article[field][start:end],
        "terms": len(bank.tokens(variant["clue"])),
    }


class Day:
    """A single verified edition with indices for explaining choices."""

    def __init__(self, pack: dict, clues: dict):
        self.pack = pack
        self.bank = clues
        self.articles = {page["id"]: page for page in pack["articles"]}
        self.answers = {item["answer"]: item for item in clues["candidates"]}
        self.by_story = defaultdict(list)
        for word in self.answers.values():
            self.by_story[word["article_id"]].append(word)
        self.titles = sorted(
            self.articles, key=lambda key: (self.articles[key]["published_at"], key), reverse=True
        )
        self.summary = {
            k: pack[k]
            for k in (
                "date",
                "index_count",
                "index_hash",
                "retrieved_at",
                "digest",
                "excluded",
                "counts",
            )
        }
        self.summary.update(
            group=group(pack["date"]),
            articles=len(self.articles),
            words=sum(len(row["body"].split()) for row in self.articles.values()),
            references=sum(len(row["citations"]) for row in self.articles.values()),
            bank_digest=clues["digest"],
            analysis_digest=clues["analysis_digest"],
            bank=clues["stats"],
        )

    def query(self, *, term="", topic="all", selected: set | None = None, offset=0, limit=25):
        if type(term) is not str or len(term) > 120 or topic not in ("all", *TOPICS):
            raise ValueError("Invalid news query")
        if not (0 <= offset <= 100_000 and 1 <= limit <= 100):
            raise ValueError("Invalid news page")
        q = term.casefold().strip()
        result = []
        for key in self.titles:
            article = self.articles[key]
            if selected is not None and key not in selected:
                continue
            if topic != "all" and article["topic"] != topic:
                continue
            if q and q not in article["title"].casefold() and q not in article["body"].casefold():
                continue
            result.append(
                {
                    "id": key,
                    "title": article["title"],
                    "topic": article["topic"],
                    "published_at": article["published_at"],
                    "section": article["section"],
                    "word_count": len(article["body"].split()),
                    "candidates": len(self.by_story.get(key, ())),
                    "references": len(article["citations"]),
                }
            )
        return {"total": len(result), "offset": offset, "items": result[offset : offset + limit]}

    def story(self, key: str):
        if key not in self.articles:
            raise LookupError("Unknown article")
        article = self.articles[key]
        return {
            "article": article,
            "credit": self.pack["credit"],
            "candidates": [
                {**entry, "variants": [excerpt(article, v) for v in entry["variants"]]}
                for entry in self.by_story.get(key, ())
            ],
            "full_access": [who for who, t in zip(PERSONAS, CORE, strict=True) if t == article["topic"]],
        }

    def evidence(self, choice: dict):
        if self.pack["digest"] != choice["edition_digest"]:
            raise ValueError("Replay requires the original reading edition")
        out = {}
        for w in choice["words"]:
            entry = self.answers[w["answer"]]
            article = self.articles[w["article_id"]]
            option = entry["variants"][w["variant_index"]]
            if (
                entry["article_id"] != article["id"]
                or option["clue"] != w["clue"]
                or option["cue"] != w["cue"]
                or option.get("partial", False) != w.get("partial", False)
            ):
                raise ValueError("Choice does not match the saved clue bank")
            out[w["id"]] = {
                **entry,
                "variants": [excerpt(article, v) for v in entry["variants"]],
                "published_at": article["published_at"],
                "section": article["section"],
                "article_words": len(article["body"].split()),
                "signals": article["signals"],
                "text_hash": article["text_hash"],
            }
        return out


class Library:
    """One library per app process. Never refresh a reading while a run is live."""

    def __init__(
        self,
        data: Path = DATA,
        *,
        layout_limit=LAYOUTS,
        layout_seed=LAYOUT_SEED,
        max_nodes=SEARCH_NODES,
        allowed_days=None,
    ):
        self.data = data
        self.settings = {
            "layout_limit": layout_limit,
            "layout_seed": layout_seed,
            "max_nodes": max_nodes,
        }
        # Building a future edition on disk must not expose it through the
        # dashboard, search, practice runs or tests. Only the release tool
        # explicitly opens additional days before publishing their results.
        if allowed_days is None:
            available = set(DEVELOPMENT)
            index = data / "results" / "index.json"
            if index.is_file():
                for entry in json.loads(index.read_bytes())["runs"]:
                    available.update(entry["days"])
        else:
            available = set(allowed_days)
        self.days = tuple(
            sorted(
                p.name[:10]
                for p in (data / "news").glob("*.json.gz")
                if re.fullmatch(r"\d{4}-\d\d-\d\d\.json\.gz", p.name)
                and p.name[:10] in available
                and (data / "banks" / p.name).is_file()
            )
        )
        self.blocks = [
            list(DEVELOPMENT[k : k + 5])
            for k in (0, 5)
            if set(DEVELOPMENT[k : k + 5]).issubset(self.days)
        ]
        self.code = code_manifest()
        self._snapshot = lru_cache(maxsize=24)(self._open)
        self._day = lru_cache(maxsize=24)(self._read)
        self._edition = lru_cache(maxsize=12)(self._construct)
        self._lock = threading.RLock()

    def _open(self, day):
        """Pin both files and check their content hashes before listing totals.

        Only the catalogue and the input fingerprint can use this fast path.
        Every reader, editor and article request goes through day() below.
        """
        if day not in self.days:
            raise LookupError(f"No complete edition for {day}")

        def unpack(kind):
            path = self.data / kind / f"{day}.json.gz"
            data = json.loads(gzip.decompress(path.read_bytes()))
            if data["date"] != day or data["digest"] != news.digest(
                {k: v for k, v in data.items() if k != "digest"}
            ):
                raise ValueError(f"Invalid {kind} date or digest for {day}")
            return data

        pack, clues = unpack("news"), unpack("banks")
        if (
            pack["credit"] != news.ATTRIBUTION
            or pack["schema"] != 1
            or pack["excluded"].get("missing")
            or clues["format"] != 1
            or clues["edition_digest"] != pack["digest"]
        ):
            raise ValueError(f"Invalid or mismatched inputs for {day}")
        return Day(pack, clues)

    def _read(self, day):
        snapshot = self._snapshot(day)
        news.verify(snapshot.pack)
        bank.verify(snapshot.pack, snapshot.bank)
        return snapshot

    def day(self, day) -> Day:
        with self._lock:
            return self._day(day)

    def _construct(self, day, budget):
        book = self.day(day)
        return Edition(book.pack, book.bank, budget=budget, **self.settings)

    def edition(self, day, budget="full") -> Edition:
        if budget not in BUDGETS:
            raise ValueError("Unknown reading budget")
        with self._lock:
            return self._edition(day, budget)

    def verify_inputs(self, days, *, rebuild=False):
        for day in days:
            record = self.day(day)
            if rebuild:
                # Cached labels control which reader sees a body. Recreate
                # them for every story, including those without any clues.
                for story in record.pack["articles"]:
                    decision = topic(story["title"], story["body"], story["section"])
                    if decision != (story["topic"], story["signals"]):
                        raise ValueError(f"Changed reading access for {day} article {story['id']}")
            analysis = syntax.load(record.pack, self.data / "syntax")
            if analysis["digest"] != record.bank["analysis_digest"]:
                raise ValueError(f"Mismatched syntax for {day}")
            if rebuild and bank.compile_bank(record.pack, analysis) != record.bank:
                raise ValueError(f"Changed clue bank for {day}")

    def identity(self, days) -> str:
        with self._lock:
            return news.digest(
                [
                    self.code["digest"],
                    self.settings,
                    [(d, self._snapshot(d).bank["digest"]) for d in sorted(set(days))],
                ]
            )

    def list(self):
        with self._lock:
            rows = [self._snapshot(day).summary for day in self.days]
        return {
            "editions": rows,
            "blocks": self.blocks,
            "credit": news.ATTRIBUTION,
            "settings": self.settings,
            "engine": self.code["digest"],
            "reader": self.code["files"]["solver/reader.py"],
            "totals": {
                field: sum(row[field] for row in rows)
                for field in ("index_count", "articles", "words", "references")
            },
            "answers": sum(row["bank"]["answers"] for row in rows),
            "variants": sum(row["bank"]["variants"] for row in rows),
        }

    def inspect(self, detail):
        """Enrich a public result without changing the saved record or its digest."""

        def enrich(row):
            data = self.day(row["puzzle"]["news_date"])
            return {**row, "evidence": data.evidence(row["choice"])}

        response = enrich(detail)
        if "control" in response:
            response["control"] = enrich(response["control"])
        return response
