"""Explain saved match scores using only the frozen reader's original, masked input."""

from __future__ import annotations

import math
from collections import Counter, defaultdict

from news.acquire import canonical
from news.edition import digest
from solver import reader, referee


def _locate(reading, index, articles, who):
    """Recover character offsets and all indistinguishable sources of a visible story."""
    owners = defaultdict(list)
    for article in articles:
        public = referee._reading([article], who)[0]
        owners[(public["title"], public.get("body"))].append(article["id"])
    count = Counter((s["title"], s.get("body")) for s in reading)
    if count != {k: len(v) for k, v in owners.items()}:
        raise ValueError("The article set differs from the original reader view")
    locations = {}
    for story in reading:
        ids = sorted(owners[(story["title"], story.get("body"))])
        cursor = 0
        for text, headline in reader._units([story]):
            if not text:
                continue
            unit = index.units[len(locations)]
            if unit.text != text or unit.headline != headline:
                raise ValueError("The projected article does not match its reading index")
            start = 0
            if not headline:
                start = story["body"].index(text, cursor)
                cursor = start + len(text)
            # Equal sentences can occur in different places. The winning unit is
            # a reference into this exact index, so never look it up by its text.
            locations[id(unit)] = (story, ids, start)
    if len(locations) != len(index.units):
        raise ValueError("Incomplete reading index")
    return locations


def _record(view, audit, slot):
    if (
        digest(view) != audit["view_hash"]
        or digest({k: v for k, v in view.items() if k != "reading"}) != audit["board_hash"]
    ):
        raise ValueError("The original board and reader projection are required")
    cells = {s["id"]: reader.cells(s) for s in view["slots"]}
    confirmed = {}
    for move in audit["attempts"]:
        positions = cells.pop(move["word"])
        pattern = "".join(confirmed.get(p, ".") for p in positions)
        if pattern != move["pattern"]:
            raise ValueError("Crossings differ from the confirmed guesses")
        if move["word"] == slot:
            if "." not in pattern:
                raise LookupError("The crossings alone supplied this answer")
            return move
        if move["hit"]:
            confirmed.update(zip(positions, move["guess"], strict=True))
    raise LookupError("No recorded attempt for that entry")


def _words(index, clue):
    query = sorted({token.lower() for token, _ in reader._tokens(clue)} - reader.STOP_WORDS)
    terms = []
    for term in query:
        count = len(index.postings.get(term, ()))
        weight = 1 + math.log((1 + len(index.units)) / (1 + count))
        terms.append({"term": term, "frequency": count, "weight": weight})
    return terms


def _row(candidate, rank, conflicts, locations, weights):
    unit = candidate.unit
    selected = next(
        entry for entry in unit.spans if entry[3] == candidate.offset and entry[1] == candidate.word
    )
    position, _, capital, _ = selected
    shared = [w for w in weights if w in unit.terms]
    window = unit.terms[max(0, position - 3) : position + 4]
    nearby = [w for w in shared if w in window]
    total = math.fsum(weights.values())
    parts = {
        "coverage": 0.60 * (math.fsum(weights[w] for w in shared) / total),
        "proximity": 0.25 * (math.fsum(weights[w] for w in nearby) / total),
        "headline": 0.05 if unit.headline else 0.0,
        "capital": 0.10 if capital else 0.0,
    }
    if len(shared) != candidate.shared or abs(math.fsum(parts.values()) - candidate.score) > 1e-12:
        raise ValueError("Match contributions do not recover the original score")
    story, owners, base = locations[id(unit)]
    excerpt = reader._excerpt(candidate)
    field = "title" if unit.headline else "body"
    # Select the same occurrence even if a sentence repeats a phrase verbatim.
    limit = 144
    offset = max(0, min(candidate.offset - limit // 2, len(unit.text) - limit))
    start = base + offset
    end = start + len(excerpt)
    if story[field][start:end] != excerpt:
        raise ValueError("Reader excerpt does not match the projected article")
    return {
        "word": candidate.word,
        "rank": rank,
        "score": candidate.score,
        "conflicts": conflicts,
        "contributions": parts,
        "shared": shared,
        "nearby": nearby,
        "excerpt": excerpt,
        "title": story["title"],
        "field": field,
        "sources": [{"id": k, "span": {"field": field, "start": start, "end": end}} for k in owners],
    }


def explain(view, audit, who, slot, day, articles):
    """Reconstruct ranked matches for one saved attempt. No answer key or new reader play."""
    move = _record(view, audit, slot)
    reading = view["reading"]
    index = reader.index_reading(reading)
    clue = next(s["clue"] for s in view["slots"] if s["id"] == slot)
    pattern = move["pattern"]
    ranked = reader._rank(index, clue, len(pattern))
    original = reader._propose(slot, pattern, ranked)
    for key in ("score", "margin"):
        original[key] = round(original[key], 6)
    if canonical(original) != canonical({k: move[k] for k in original}):
        raise ValueError("Rebuilt ranking differs from the stored reader decision")
    locations = _locate(reading, index, articles, who)
    terms = _words(index, clue)
    weights = {r["term"]: r["weight"] for r in terms}
    kept = len(move["alternatives"]) + bool(move["guess"])
    candidates, excluded = [], []
    compatible = 0
    for rank, candidate in enumerate(ranked, 1):
        conflicts = [
            i
            for i, (known, letter) in enumerate(zip(pattern, candidate.word, strict=True), 1)
            if known != "." and known != letter
        ]
        if not conflicts:
            compatible += 1
            if len(candidates) < kept:
                candidates.append(_row(candidate, rank, conflicts, locations, weights))
        elif len(excluded) < 3:
            excluded.append(_row(candidate, rank, conflicts, locations, weights))
    if len(candidates) != kept or (candidates and candidates[0]["excerpt"] != move["evidence"]):
        raise ValueError("Incomplete evidence for the recorded attempt")
    return {
        "day": day,
        "reader": who,
        "slot": slot,
        "view_hash": audit["view_hash"],
        "pattern": pattern,
        "units": len(index.units),
        "terms": terms,
        "ranked": len(ranked),
        "compatible": compatible,
        "candidates": candidates,
        "excluded": excluded,
    }
