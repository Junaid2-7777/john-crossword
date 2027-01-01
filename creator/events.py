"""Conservative second pass so two differently framed reports don't fill one board."""

from __future__ import annotations

import re
from collections import Counter
from itertools import combinations

from news.topics import NEUTRAL

from .terms import BORING

_ACTION = re.compile(
    r"\b(?:traile?r|premiere|festival|cinemas?|screening|concert|lineup|award|final|match|"
    r"innings|auction|tournament|series|trophy|wickets?|championship|takeover|election|"
    r"acquisition|stake|launch|deal|appointment|summit|debate|inauguration|merger|hearing)\b",
    re.IGNORECASE,
)
_NAME = re.compile(r"\b[A-Z][A-Za-z]{2,}\b")


def names(text):
    return {
        w
        for w in _NAME.findall(text)
        if w.lower() not in NEUTRAL and w.upper() not in BORING and not _ACTION.fullmatch(w)
    }


def group(pages):
    """Merge overlapping named events for layout exclusion, keeping all news readable."""
    records = []
    for a in pages:
        context = a["title"] + " " + a["body"][:540]
        records.append(
            (a["id"], names(a["title"]), names(context), set(_ACTION.findall(context.lower())))
        )
    frequency = Counter(w for _, _, terms, _ in records for w in terms)
    roots = {key: key for key, *_ in records}

    def root(k):
        while roots[k] != k:
            k = roots[k]
        return k

    for (a, ha, na, ea), (b, hb, nb, eb) in combinations(records, 2):
        if not (ha & hb):
            continue
        shared = na & nb
        if len(shared) < 3 or (len(shared) < 5 and not (ea & eb)):
            continue
        if sum(frequency[w] <= max(6, len(pages) * 0.05) for w in shared) < 2:
            continue
        first, second = sorted((root(a), root(b)))
        roots[second] = first
    return {key: root(key) for key in roots}
