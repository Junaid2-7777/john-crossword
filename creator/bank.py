"""Compile, inspect and verify dated crossword clues from article-level evidence."""

from __future__ import annotations

import argparse
import gzip
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

from news import edition
from news.acquire import canonical, save
from news.topics import SENSITIVE
from solver.reader import STOP_WORDS, candidate_spans

from . import brieffacts, clips, commerce, events, patterns, phrases, syntax, terms, venues

ROOT = edition.ROOT / "data" / "banks"
SCRATCH = edition.ROOT / ".work" / "banks"
_GOSSIP = re.compile(
    r"\b(?:emoji\w*|streamer|instagram|discord|chatter|social media user|influencer|viral clip|"
    r"torrent|personal life|feud|relationship|gossip|ex-girlfriend|dating|boyfriend)\b",
    re.I,
)
COMMON = STOP_WORDS | frozenset(
    """
name last first new source india indian short former known person abbreviation initials letters
this that leading home city company team side place country state surname family given last
one two three said says after before about from more won wins over into after under since between
their across week day year days end news indian india month december january 2026 2027
""".split()
)
BAD = re.compile(
    r"[\[\]<>;{}@|\\*=:#…\n\r]|(?:^|\s)[-–—](?:\s|$)|"
    r"\b(?:headline|article|reportedly|click|perhaps|rumou?r|source|news item|clue|answer)\b",
    re.IGNORECASE,
)
_TOKENS = re.compile(r"[a-zA-Z]+(?:['’][a-zA-Z]+)?|\d+(?:[.,]\d+)*")


def tokens(text: str) -> set[str]:
    return {w.lower().removesuffix("'s").removesuffix("’s") for w in _TOKENS.findall(text)} - COMMON


def _normalize(text):
    return re.sub("[^a-z0-9]", "", text.lower())


def _cue(article: dict, draft: dict) -> tuple[str, list[str]]:
    """Calibrate how much of the definition can be read straight off the title.

    No guess rankings, reader parameters, label data or other days enter this test.
    """
    words = tokens(draft["clue"])
    anchors = words & tokens(article["title"])
    explicit = draft["rule"] == "headline_gap" or (
        len(anchors) >= 2 and len(anchors) / max(1, len(words)) >= 0.4
    )
    return ("direct" if explicit else "indirect"), sorted(anchors)


def partial_hint(variant: dict) -> bool:
    """One fifth or more of the clue's terms carry over, short of a strong match.

    A strong match needs two or more anchors and at least half of the clue.
    The editor works from the source wording before any player sees the puzzle.
    """
    if variant["rule"] == "headline_gap":
        return False
    shared = len(variant["anchors"])
    total = len(tokens(variant["clue"]))
    return shared > 0 and 5 * shared >= total and (shared < 2 or 2 * shared < total)


def _variant(article: dict, entry: dict, draft: dict) -> dict:
    text = draft["clue"]
    if not text or not text.strip() == text or text.endswith((".", ",")) or BAD.search(text):
        raise ValueError("print")
    if not (4 <= len(text.split()) <= 14 and len(text) < 100):
        raise ValueError("length")
    if entry["answer"].lower() in re.sub("[^a-z]", "", text.lower()):
        raise ValueError("leak")
    if SENSITIVE.search(text) or terms.RISK.search(text):
        raise ValueError("sensitivity")
    excerpt = draft["evidence"]
    if not excerpt or not re.search(r"\b" + entry["answer"] + r"\b", excerpt, re.IGNORECASE):
        raise ValueError("support")
    field = next((f for f in ("title", "body") if excerpt in article[f]), None)
    if not field:
        raise ValueError("source")
    start = article[field].index(excerpt)
    display = tokens(text)
    if not display or not display.intersection(tokens(excerpt)):
        raise ValueError("vague")
    if any(number not in excerpt for number in re.findall(r"\d+(?:[.,]\d+)*", text)):
        raise ValueError("number")
    if text.count("___") != int(draft["rule"].endswith("_gap")):
        raise ValueError("gap")
    cue, anchors = _cue(article, draft)
    quality = float(draft["quality"])
    if not 0 <= quality <= 1:
        raise ValueError("quality")
    variant = {
        "clue": text,
        "rule": draft["rule"],
        "cue": cue,
        "quality": round(quality, 4),
        "anchors": anchors,
        "evidence": {"field": field, "start": start, "end": start + len(excerpt)},
    }
    if partial_hint(variant):
        variant["partial"] = True
    return variant


def _choose(variants: list[dict]) -> list[dict]:
    def rank(v):
        return (
            v["rule"].endswith("_gap"),
            -v["quality"],
            abs(8 - len(v["clue"].split())),
            len(v["clue"]),
            v["rule"],
            v["clue"],
            v["evidence"]["start"],
        )

    options = []
    for cue in ("direct", "indirect"):
        group = [v for v in variants if v["cue"] == cue]
        if group:
            options.append(min(group, key=rank))
    return options


def _people(sentences) -> set[str]:
    """Corroborate a person with repeated tagging or adjacent personal-name tokens."""
    mentions = Counter()
    names = set()
    for sent in sentences:
        previous = None
        for token in sent.tokens:
            if token.entity != "PERSON":
                previous = None
                continue
            word = token.text.upper()
            mentions[word] += 1
            if previous:
                names.update((previous, word))
            previous = word
    return names | {word for word, count in mentions.items() if count >= 2}


def _drafts(pack: dict, analysis: dict, stats: dict):
    pages = pack["articles"]
    clusters = events.group(pages)
    stats["related_reports"] = len(pages) - len(set(clusters.values()))
    frequency = Counter(word for a in pages for word in {w for w, _, _ in candidate_spans(a["title"])})
    for article in pages:
        if _GOSSIP.search(article["title"]):
            continue
        entries = terms.options(article, frequency)
        if not entries:
            continue
        stats["eligible_stories"] += 1
        stats["eligible_terms"] += len(entries)
        sentences = list(syntax.sentences(article, analysis))
        people = _people(sentences)
        phrases_by_word = phrases.proposals(article, sentences)
        excerpts = clips.proposals(sentences, {w["answer"] for w in entries if w["kind"] == "name"})
        for entry in entries:
            entry["event_id"] = clusters[entry["article_id"]]
            word = entry["answer"]
            entry["person"] = (
                entry["kind"] == "name"
                and word in people
                and not any(d["rule"] == "mount" for d in phrases_by_word.get(word, ()))
            )
            options = (
                patterns.propose(article, entry)
                + brieffacts.propose(article, entry)
                + commerce.propose(article, entry)
                + venues.propose(article, entry)
                + phrases_by_word.get(word, [])
                + excerpts.get(word, [])
            )
            good = []
            for draft in options:
                stats["drafts"] += 1
                try:
                    variant = _variant(article, entry, draft)
                except ValueError as e:
                    stats["rejections"][str(e)] += 1
                    continue
                good.append(variant)
            if good:
                yield entry, good


def compile_bank(pack: dict, analysis: dict) -> dict:
    if pack["digest"] != analysis["edition_digest"]:
        raise ValueError("Parse from another edition")
    stats = {
        "articles": len(pack["articles"]),
        "eligible_stories": 0,
        "eligible_terms": 0,
        "drafts": 0,
        "rejections": Counter(),
    }
    staged = list(_drafts(pack, analysis, stats))
    owners = defaultdict(set)
    for entry, options in staged:
        for item in options:
            owners[_normalize(item["clue"])].add(entry["answer"])
    choices = defaultdict(list)
    for entry, options in staged:
        usable = [item for item in options if len(owners[_normalize(item["clue"])]) == 1]
        stats["rejections"]["ambiguous"] += len(options) - len(usable)
        variants = _choose(usable)
        if not variants:
            continue
        gap_only = all(v["rule"].endswith("_gap") for v in variants)
        quality = 0.46 * entry["quality"] + 0.54 * max(v["quality"] for v in variants)
        quality = round(min(1, max(0, quality + 0.04 * (len(variants) == 2) - 0.19 * gap_only)), 5)
        choices[entry["answer"]].append({**entry, "quality": quality, "variants": variants})
    approved = [
        min(choices[k], key=lambda item: (-item["quality"], item["article_id"])) for k in sorted(choices)
    ]
    all_variants = [v for c in approved for v in c["variants"]]
    stats.update(
        answers=len(approved),
        stories=len({c["article_id"] for c in approved}),
        variants=len(all_variants),
        topics=dict(Counter(c["topic"] for c in approved)),
        cues=dict(Counter(v["cue"] for v in all_variants)),
        rules=dict(Counter(v["rule"] for v in all_variants)),
        paired=sum(len(c["variants"]) == 2 for c in approved),
        people=sum(c["person"] for c in approved),
    )
    stats["rejections"] = dict(stats["rejections"])
    bank = {
        "format": 1,
        "date": pack["date"],
        "edition_digest": pack["digest"],
        "analysis_digest": analysis["digest"],
        "stats": stats,
        "candidates": approved,
    }
    bank["digest"] = edition.digest(bank)
    return bank


def verify(pack: dict, bank: dict):
    if bank["format"] != 1 or bank["date"] != pack["date"] or bank["edition_digest"] != pack["digest"]:
        raise ValueError("Clue bank belongs to a different edition")
    if bank["digest"] != edition.digest({k: v for k, v in bank.items() if k != "digest"}):
        raise ValueError("Modified bank contents")
    pages = {a["id"]: a for a in pack["articles"]}
    clusters = events.group(pack["articles"])
    seen = set()
    for entry in bank["candidates"]:
        word = entry["answer"]
        article = pages[entry["article_id"]]
        if (
            word in seen
            or article["topic"] != entry["topic"]
            or not terms.allowable(article)
            or _GOSSIP.search(article["title"])
            or entry["event_id"] != clusters[article["id"]]
        ):
            raise ValueError("Duplicate or unsupported answer")
        seen.add(word)
        for field in ("title", "body"):
            start, end = entry["span"][field]
            if (word, start, end) not in candidate_spans(article[field]):
                raise ValueError("Wrong answer span")
        variants = entry["variants"]
        if not variants or len(variants) > 2 or len({v["cue"] for v in variants}) != len(variants):
            raise ValueError("Invalid clue count or cue labels")
        for v in variants:
            span = v["evidence"]
            evidence = article[span["field"]][span["start"] : span["end"]]
            if _variant(article, entry, {**v, "evidence": evidence}) != v:
                raise ValueError("Changed clue provenance")
    if len(seen) != bank["stats"]["answers"]:
        raise ValueError("Answer count disagrees with bank")


def load(pack: dict, root: Path = ROOT) -> dict:
    path = root / (pack["date"] + ".json.gz")
    bank = json.loads(gzip.decompress(path.read_bytes()))
    verify(pack, bank)
    return bank


def store(pack: dict, bank: dict, root: Path = ROOT):
    verify(pack, bank)
    path = root / (pack["date"] + ".json.gz")
    if path.exists() and root != SCRATCH and load(pack, root)["digest"] != bank["digest"]:
        raise FileExistsError(f"Refusing to overwrite {path}")
    save(path, gzip.compress(canonical(bank), compresslevel=9, mtime=0))


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("days", nargs="+")
    cli.add_argument(
        "--raw", action="store_true", help="Development only. Write to private scratch space."
    )
    cli.add_argument("--check", action="store_true", help="Recompile and compare only")
    args = cli.parse_args()
    for day in args.days:
        pack = edition.build(day) if args.raw else edition.load(day)
        analysis = syntax.load(pack, syntax.SCRATCH if args.raw else syntax.ROOT)
        bank = compile_bank(pack, analysis)
        print(day, bank["digest"][:10], bank["stats"], flush=True)
        home = SCRATCH if args.raw else ROOT
        if args.check:
            if bank != load(pack, home):
                raise ValueError(f"Changed bank for {day}")
        else:
            store(pack, bank, home)


if __name__ == "__main__":
    main()
