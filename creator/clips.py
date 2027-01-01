"""Short fill-in clues adapted from a self-contained news clause.

A printed gap is one conventional clue format. Its use is limited at the
puzzle level. Descriptive clues receive higher editorial quality.
"""

from __future__ import annotations

import re

from news.topics import SENSITIVE
from solver.reader import STOP_WORDS

from .patterns import matches_person, omit_amount
from .syntax import Sentence
from .terms import BORING, RISK

GAP = "___"
_FRAGMENT = re.compile(
    r"\b(?:this|that day|those|these|yesterday|tomorrow|there|then|earlier|here|"
    r"their|they|them|he|his|him|she|her|it|we|you|I|our|reports?|reported|reportedly|alleged|"
    r"reuters|times of india|news18|pti|ndtv|the hindu|quot\w*|journalist|byline|"
    r"the date|the event|the company|statement|story|confirmed|announcement|agencies|leaks?|leaked|"
    r"requests? for comment|declined to comment|unavailable for comment|"
    r"(?:did not|didn['’]t) (?:immediately )?respond|"
    r"could not be reached|was present as well|drew online attention|sources differ|"
    r"the (?:commission|committee|panel|board|department|agency) (?:said|says)|"
    r"denies|denied|post|told|fans react|posts|urges|calls for|expect\w*|court|"
    r"the incident|the case|related|likely|also|apparently|claimed|some|amid|"
    r"another|latest|next week|last week|next month|fans react|live updates|"
    r"see|watch|read|details|here|now|know|explained|rumou?rs?|trends?|amid|"
    r"yours|before that|meanwhile|but|still|thus|later|is expected|could|might|"
    r"may|what|why|how|after that|in detail|refused|controvers\w*|critici\w*|"
    r"complaint|probe|conflict|clash|prosecution|hearing|controversy|backlash|"
    r"former lover|injur\w*|vows|toll|plea|vigil|protest\w*|attack\w*)\b",
    re.IGNORECASE,
)
LEADING = re.compile(
    r"^(?:And|It|The same|For|Yet|According|With|But|So|In|As|When|Even|While|No|"
    r"After|At|Over|Meanwhile|If|There|Both|One|Another|Despite|Only|Of|By|On|Also|From|"
    r"This|That|Earlier|Before|Reports|Speaking|Notably|His|Its|Their|Whether|However)\b"
)
_MARKS = re.compile(r"[<>_{}\[\]#=;|\\…“”\"~^?!()]|(?:^|\s)[—–-](?:\s|$)|\.\.\.")
_FINAL = re.compile(
    r"\b(?:before|after|said|says|between|behind|over|under|with|versus|against|which|"
    r"on|off|by|of|a|an|in|is|was|from|at|until|above|through|beyond|as|the|per|"
    r"for|has|have|had|to|into|and|if|or|but|most|will|than|amid|so|more|set|that|"
    r"what|both|can|first|no|next|be|during)$",
    re.I,
)


def _acceptable(text: str, count: int) -> bool:
    if not (5 <= count <= 12 and len(text) <= 82):
        return False
    if _MARKS.search(text) or _FINAL.search(text) or _FRAGMENT.search(text):
        return False
    if text[-1] in "',:-/" or "," in text or "%" in text or re.search(r"\w\.[a-z]{2,}\b", text):
        return False
    return not (SENSITIVE.search(text) or RISK.search(text))


def proposals(sentences: list[Sentence], words: set[str]):
    out = {word: [] for word in words}
    # The parser may retain only a subset of sentences. Its source contains
    # the entire field, including qualifications in otherwise skipped lines.
    title = next((s.source for s in sentences if s.field == "title"), "")
    body = "\n".join(dict.fromkeys(s.source for s in sentences if s.field == "body"))
    # A single PERSON tag is weak evidence for a place or product in a headline.
    people = {
        (a.text, b.text)
        for s in sentences
        for a, b in zip(s.tokens, s.tokens[1:], strict=False)
        if a.entity == b.entity == "PERSON"
    }
    for s in sentences:
        header = s.field == "title"
        # Use whole parser sentences only. In particular, 'as' or a currency
        # comma may be essential to the predicate which precedes it.
        text = s.text.strip().removesuffix(".")
        count = len(text.split())
        if not text or LEADING.search(text) or not _acceptable(text, count):
            continue
        if omit_amount(title, body, text):
            continue
        if re.search(r"\b(?:Rs|USD|INR|about|such|described|emerged|over)$", text, re.I):
            continue
        if len(text) < len(s.source) - s.tokens[0].start:
            suffix = s.source[s.tokens[0].start + len(text) :]
            if suffix.startswith(".") and len(suffix) > 1 and not suffix[1].isspace():
                continue
        if not any(t.tag.startswith("VB") for t in s.tokens):
            continue
        if not any(t.dep in {"nsubj", "nsubjpass"} for t in s.tokens):
            continue
        concrete = {
            t.text
            for t in s.tokens
            if t.tag in {"NNP", "NNPS"}
            and t.text.upper() not in BORING
            and t.text[:1].isupper()
            and len(t.text) >= 3
            and t.entity not in {"DATE", "TIME", "MONEY", "QUANTITY", "PERCENT"}
        }
        for i, token in enumerate(s.tokens):
            answer = token.text.upper()
            if answer not in words or token.tag not in {"NNP", "NNPS"} or token.text.isupper():
                continue
            if len(people) > 1 and not matches_person(title, body, answer, s.text, people=people):
                continue
            if not (concrete - {token.text}) or token.dep in {
                "aux",
                "auxpass",
                "case",
                "det",
                "mark",
                "advmod",
            }:
                continue
            a, b = token.start - s.tokens[0].start, token.end - s.tokens[0].start
            if (a and text[a - 1] not in " ") or (b != len(text) and text[b] not in " .'’"):
                continue
            clue = text[:a] + GAP + text[b:]
            if answer.lower() in re.sub("[^a-z]", "", clue.lower()):
                continue
            if (
                len(
                    {t.text.lower() for t in s.tokens if t.text.isalnum()}
                    - STOP_WORDS
                    - {answer.lower()}
                )
                < 3
            ):
                continue
            quality = (
                0.40
                + 0.06 * (len(concrete - {token.text}) >= 2)
                + 0.08 * (count <= 10)
                + 0.05 * (token.dep in {"nsubj", "nsubjpass", "dobj", "pobj"})
                + 0.04 * bool(header)
                + 0.02 * (0 < i < len(s.tokens) - 1)
            )
            out[answer].append(
                {
                    "clue": clue,
                    "rule": "headline_gap" if header else "detail_gap",
                    "quality": round(quality, 3),
                    "evidence": s.text,
                }
            )
    return out
