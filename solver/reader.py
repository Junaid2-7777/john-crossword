"""Frozen, stateless news reader. Run this file directly with the JSON-lines protocol.

The only input is a public board, projected text and two booleans per guess.
No imports from the rest of the engine, including when launched as a script.
"""

from __future__ import annotations

import json
import math
import re
import sys
from collections import defaultdict, namedtuple
from types import MappingProxyType

_FUNCTION_WORDS = """
a an the and or nor but as if so yet of to from by at for in on into with
without onto over under through about between after before up down off out
its his her their our your my it he she they we you me him them us this
that those these there here who whose whom what why when where how which
is was are were be being been has have had do did does will would should
could can may might must not than then also very just
"""
STOP_WORDS = frozenset(_FUNCTION_WORDS.split())
MIN_SCORE = 0.35
MIN_LEAD = 0.05

# Keep compounds intact so e.g. a piece of a hyphenated name is never a span.
_TOKEN = re.compile(r"[\w\u0300-\u036f]+(?:[-'’ʼ‐‑][\w\u0300-\u036f]+)*")
_BOUNDARY = re.compile(r"(?:[.!?][\"'’”)]*[^\S\n]+|\n+)")
_NONLETTER = re.compile("[^a-z]")


def _tokens(text):
    for match in _TOKEN.finditer(text):
        token = match.group()
        if token[-2:].lower() in ("'s", "’s", "ʼs"):
            token = token[:-2]
        yield token, match.start()


def _eligible(token):
    return (
        3 <= len(token) <= 9 and token.isascii() and token.isalpha() and token.lower() not in STOP_WORDS
    )


def candidate_spans(text):
    """Yield uppercase words and zero-based, half-open source character offsets."""
    for token, start in _tokens(text):
        if _eligible(token):
            yield token.upper(), start, start + len(token)


def _units(reading):
    for story in reading:
        yield story["title"], True
        body = story.get("body", "")
        start = 0
        for match in _BOUNDARY.finditer(body):
            yield body[start : match.end()].strip(), False
            start = match.end()
        if start < len(body):
            yield body[start:].strip(), False


_Unit = namedtuple("_Unit", "text headline terms spans")
_Index = namedtuple("_Index", "units postings")
_Candidate = namedtuple("_Candidate", "word score shared unit offset")


def index_reading(reading):
    """Compile a projected day. All data in the index is immutable and public."""
    units = []
    postings = defaultdict(list)
    for text, headline in _units(reading):
        if not text:
            continue
        tokens = list(_tokens(text))
        terms = tuple(t.lower() for t, _ in tokens)
        spans = tuple(
            (pos, t.upper(), t[0].isupper(), start)
            for pos, (t, start) in enumerate(tokens)
            if _eligible(t)
        )
        for term in dict.fromkeys(terms):
            if term not in STOP_WORDS:
                postings[term].append(len(units))
        units.append(_Unit(text, headline, terms, spans))
    return _Index(tuple(units), MappingProxyType({k: tuple(v) for k, v in postings.items()}))


def _rank(index, clue, length):
    """Score the strongest occurrence of each distinct answer before crossings."""
    query = sorted({t.lower() for t, _ in _tokens(clue)} - STOP_WORDS)
    if not query:
        return ()
    normalized = _NONLETTER.sub("", clue.lower())
    weights = {}
    shared = defaultdict(list)
    for term in query:
        matches = index.postings.get(term, ())
        weights[term] = 1 + math.log((1 + len(index.units)) / (1 + len(matches)))
        for uid in matches:
            shared[uid].append(term)
    total = math.fsum(weights.values())
    best = {}
    for uid, terms in shared.items():
        unit = index.units[uid]
        coverage = math.fsum(weights[t] for t in terms) / total
        base = 0.60 * coverage + 0.05 * unit.headline
        for pos, word, capital, offset in unit.spans:
            if len(word) != length or word.lower() in normalized:
                continue
            nearby = unit.terms[max(0, pos - 3) : pos + 4]
            proximity = math.fsum(weights[t] for t in terms if t in nearby) / total
            score = round(base + 0.25 * proximity + 0.10 * capital, 12)
            if word not in best or score > best[word].score:
                best[word] = _Candidate(word, score, len(terms), unit, offset)
    return sorted(best.values(), key=lambda item: (-item.score, item.word))


def _excerpt(candidate, limit=144):
    """Keep the actual matched spelling in a short, verbatim piece of the unit."""
    text = candidate.unit.text
    if len(text) <= limit:
        return text
    left = max(0, min(candidate.offset - limit // 2, len(text) - limit))
    return text[left : left + limit]


def _propose(word_id, pattern, candidates):
    if "." not in pattern:
        return {
            "word": word_id,
            "guess": pattern,
            "pattern": pattern,
            "score": 1.0,
            "margin": 1.0,
            "reason": "Every letter is confirmed by a crossing.",
            "evidence": "",
            "alternatives": [],
        }
    known = [(i, c) for i, c in enumerate(pattern) if c != "."]
    compatible = []
    for item in candidates:
        if all(item.word[i] == c for i, c in known):
            compatible.append(item)
            if len(compatible) == 4:
                break
    top = compatible[0] if compatible else None
    score = top.score if top else 0.0
    margin = round(score - (compatible[1].score if len(compatible) > 1 else 0.0), 12)
    guess = ""
    if not top:
        reason = (
            "No matching text fits the confirmed letters."
            if known
            else ("No candidate of this length shares a clue term.")
        )
    elif not known and top.shared < 2:
        reason = "Only one clue term matches and no letters are confirmed."
    elif score < MIN_SCORE:
        reason = "The best match falls below the evidence threshold."
    elif margin < MIN_LEAD:
        reason = "The two strongest candidates are too close to call."
    else:
        guess = top.word
        source = "headline" if top.unit.headline else "sentence"
        reason = (
            f"One clue term matches a {source}."
            if top.shared == 1
            else f"{top.shared} clue terms match a {source}."
        )
        if known:
            reason += (
                " One letter confirmed." if len(known) == 1 else f" {len(known)} letters confirmed."
            )
    alternatives = [
        {"word": c.word, "score": round(c.score, 6)}
        for c in (compatible[1:] if guess else compatible[:3])
    ]
    return {
        "word": word_id,
        "guess": guess,
        "pattern": pattern,
        "score": score,
        "margin": margin,
        "reason": reason,
        "evidence": _excerpt(top) if top else "",
        "alternatives": alternatives,
    }


def cells(slot):
    """Coordinates in reading order. The public contract uses one-based indices."""
    down = slot["direction"] == "down"
    return tuple((slot["row"] + i * down, slot["col"] + i * (not down)) for i in range(slot["length"]))


def decisions(view, *, index=None):
    """Yield a committed guess. Resume only with {hit: bool, stop: bool}."""
    if index is None:
        index = index_reading(view["reading"])
    open_slots = {s["id"]: cells(s) for s in view["slots"]}
    rankings = {s["id"]: _rank(index, s["clue"], s["length"]) for s in view["slots"]}
    neighbors = {
        k: {j for j, b in open_slots.items() if j != k and set(a).intersection(b)}
        for k, a in open_slots.items()
    }
    confirmed = {}
    while open_slots:
        # Keep the first canonical slot on ties, including a forced blank.
        best_priority = None
        for key, positions in open_slots.items():
            pattern = "".join(confirmed.get(p, ".") for p in positions)
            move = _propose(key, pattern, rankings[key])
            priority = (
                (
                    ("." not in pattern),
                    move["margin"],
                    move["score"],
                    len(neighbors[key].intersection(open_slots)),
                )
                if move["guess"]
                else (-1,)
            )
            if best_priority is None or priority > best_priority:
                best_priority, choice = priority, move
        choice["score"] = round(choice["score"], 6)
        choice["margin"] = round(choice["margin"], 6)
        positions = open_slots.pop(choice["word"])
        reply = yield choice
        if (
            not isinstance(reply, dict)
            or reply.keys() != {"hit", "stop"}
            or not all(type(v) is bool for v in reply.values())
        ):
            raise ValueError("Expected a hit and stop flag")
        if reply["stop"]:
            return
        if reply["hit"]:
            confirmed.update(zip(positions, choice["guess"], strict=True))
    raise ValueError("Expected stop after the last possible guess")


def _restrict_io(event, args):
    # Defense in depth for this fixed process. A Python hook is not an OS sandbox.
    if event == "open" or event.startswith(("socket.", "os.", "subprocess.", "ctypes.")):
        raise PermissionError("The player can use its input and output pipes only")


def _main():
    sys.addaudithook(_restrict_io)
    game = decisions(json.loads(sys.stdin.buffer.readline()))
    move = next(game)
    while True:
        print(json.dumps(move, ensure_ascii=False, separators=(",", ":")), flush=True)
        reply = json.loads(sys.stdin.buffer.readline())
        try:
            move = game.send(reply)
        except StopIteration:
            return


if __name__ == "__main__":
    _main()
