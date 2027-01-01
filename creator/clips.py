"""Short fill-in clues adapted from a self-contained news clause.

A printed gap is one conventional clue format. Its use is limited at the
puzzle level. Descriptive clues receive higher editorial quality.
"""

from __future__ import annotations

import re

from news.topics import SENSITIVE
from solver.reader import STOP_WORDS

from .syntax import Sentence
from .terms import BORING, RISK

GAP = "___"
_FRAGMENT = re.compile(
    r"\b(?:this|that day|those|these|yesterday|tomorrow|there|then|earlier|here|"
    r"their|they|them|he|his|him|she|her|it|we|you|I|our|reports?|reported|reportedly|alleged|"
    r"reuters|times of india|news18|pti|ndtv|the hindu|quot\w*|journalist|byline|"
    r"the date|the event|the company|statement|story|confirmed|announcement|agencies|"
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
_CUT = re.compile(
    r",\s+(?:(?:according to|after|though|a report|while|where|which|when|saying|as|adding)\b|"
    r"(?:[A-Z][\w'’/-]+ ){1,5}(?:reported|said)\b)|\s+(?:as|because|before|after|"
    r"while|although|where|according to|saying|amid)\s+|[;:|]| [–—] ",
    re.IGNORECASE,
)
_MARKS = re.compile(r"[<>_{}\[\]#=;|\\…“”\"~^?!()]|(?:^|\s)[—–-](?:\s|$)|\.\.\.")
_FINAL = re.compile(
    r"\b(?:before|after|said|says|between|behind|over|under|with|versus|against|which|"
    r"on|off|by|of|a|an|in|is|was|from|at|until|above|through|beyond|as|the|per|"
    r"for|has|have|had|to|into|and|if|or|but|most|will|than|amid|so|more|set|that|"
    r"what|both|can|first|no|next|be|during)$",
    re.I,
)


def _portions(sentence: Sentence):
    text = sentence.text.strip().rstrip(".")
    if not text or LEADING.search(text):
        return
    if len(text.split()) <= 12:
        yield text, False
    # Preserve quoted wording. Only shorten at an independently meaningful break.
    cuts = [m.start() for m in _CUT.finditer(text)]
    for cut in reversed(cuts[:2]):
        excerpt = text[:cut].strip()
        if len(excerpt.split()) <= 12 and excerpt != text and "," not in excerpt:
            yield excerpt, True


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
    for s in sentences:
        header = s.field == "title"
        joins = [t for t in s.tokens if t.tag.startswith("VB") or t.dep in {"ROOT", "acl"}]
        for excerpt, cut in _portions(s):
            count = len(excerpt.split())
            if not _acceptable(excerpt, count):
                continue
            start = s.tokens[0].start
            end = start + len(excerpt)
            verbs = [t for t in joins if t.end <= end and t.tag.startswith("VB")]
            if not verbs:
                continue
            if sum(t.tag == "MD" for t in s.tokens if t.end <= end) > 1:
                continue
            # Text evidence must be concrete even after the target is removed.
            span = [t for t in s.tokens if t.end <= end]
            roots = [t for t in span if t.dep == "ROOT"]
            if not roots or (cut and not any(t.dep in {"nsubj", "nsubjpass"} for t in span)):
                continue
            if cut and any(
                t.dep in {"dobj", "attr", "xcomp", "ccomp", "pobj", "acomp", "conj"}
                and s.tokens[t.head] in roots
                and t.start >= end
                for t in s.tokens
            ):
                continue
            concrete = {
                t.text for t in span if t.tag in {"NNP", "NNPS"} and t.text.upper() not in BORING
                and t.text[:1].isupper() and len(t.text)>=3
                and t.entity not in {"DATE","TIME","MONEY","QUANTITY","PERCENT"}
            }
            for i, token in enumerate(span):
                answer = token.text.upper()
                if answer not in words or token.tag not in {"NN", "NNS", "NNP", "NNPS"}:
                    continue
                if not (concrete - {token.text}):
                    continue
                if token.dep in {"aux", "auxpass", "case", "det", "mark", "advmod"}:
                    continue
                a, b = token.start - start, token.end - start
                if (a and excerpt[a - 1] not in " ,") or (
                    b != len(excerpt) and excerpt[b] not in " ,.'’"
                ):
                    continue
                clue = excerpt[:a] + GAP + excerpt[b:]
                if answer.lower() in re.sub("[^a-z]", "", clue.lower()):
                    continue
                if (
                    len(
                        {t.text.lower() for t in span if t.text.isalnum()}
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
                    - 0.03 * cut
                    + 0.04 * bool(header)
                    + 0.02 * (0 < i < len(span) - 1)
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
