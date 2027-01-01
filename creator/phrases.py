"""Grounded short definitions from named participants and their predicates.

These rules consume the cached English dependency parse, never the solution
history. We retain the unedited sentence beside each proposed clue.
"""

from __future__ import annotations

import re
from collections import Counter, defaultdict
from dataclasses import dataclass

from news.topics import SENSITIVE

from .categories import BUSINESSES, CITIES, CLUBS, COUNTRIES, STATES
from .patterns import _BREAK, _DOUBT, _PERSON, _SCORELINE, matches_person, omit_amount
from .syntax import Sentence
from .terms import BORING, RISK

TITLES = frozenset(
    """
mr ms mrs dr former ex shri pm cm minister chief president prime finance chairman leader
governor justice singer coach captain deputy interior defence national technology ceo co
acting minister director secretary head general sir justice state additional senior supreme
assistant managing advocate judge india ministry director managing union professor officer
justice club united district major adviser secretary film actor speaker times press
tamil nadu andhra pradesh madhya uttar west bengal south africa gulf financial labs ports
company limited finance partners group emirates finserv foundation corporation association
venture ventures airlines enterprises capital funds securities services player stars steel
motors sport sports golden city airport hospital hospital police holdings funds power
platforms industries industrial chemicals telecom centre telecom budget card engineering
division research institute politics commission department telecommunications transport
academy educational hotel head community national myanmar infotech technologies press
asia europe arab council province party temple central local name cricket united public
government global exchange foods payments consumer court industrial international union
""".split()
)
LEADERS = re.compile(
    r"\b(?:chief minister|minister|athlete|actor|actress|author|batter|bat[s]?man|bowler|captain|"
    r"coach|cricketer|singer|director|governor|president|filmmaker|politician|comedian|"
    r"former|CEO|writer|founder|pacer|spinner|striker|defender|rapper|star|musician|player)\b",
    re.I,
)
AMBIGUOUS = re.compile(
    r"\b(?:this|that day|those|these|here|he|she|him|them|us|we|our|I|me|you|his former|"
    r"the matter|the same|some|the two|they|then|again|their own|it|today|yesterday|"
    r"tomorrow|earlier|later|according|reportedly|allegedly|reports?|claimed|reporting|"
    r"report|seems?|believes?|rumou?red|appears?|expect(?:s|ed)?|tipped|said|says?|"
    r"this week|now|just|currently|also|once more|first time|there|another|yet|probably)\b",
    re.I,
)
SPORT = re.compile(
    r"\b(?:beat|beats|defeat(?:s|ed)?|lost|draw|drew|wins?|won|scor(?:e|es|ed)|face[ds]?|play(?:s|ed)?|"
    r"reached|bowl(?:s|ed)?|host(?:s|ed)?|top(?:s|ped)?|wickets?|innings|semi-final|"
    r"finals?|strikers?|match|runs?|squad|league|signed|chased|club|captain|series|overs|games?)\b",
    re.I,
)
BAD = re.compile(
    r"[:;…!?|\\\[\]{}=@<>]|(?:^|\s)[–—-](?:$|\s)|\.\.\.|"
    r"\b(?:alleges?|objections?|personal|contretemps|suspended|condemns?|accus\w*|"
    r"problem|cheat\w*|troubl\w*|offensive|mistakes?|term(?:s)?|hint(?:s|ed)?|rumours?|"
    r"probes?|couple|viral|anger|disput\w*|critici\w*|slams?|controvers\w*|prank|"
    r"announc\w* plans|denie\w*|scuffle|scandal|outrage|breaking|know|read|prosecution|"
    r"resigned|court|hearing|threat\w*|the change|the deal|the match|the game|this|that day)\b",
    re.I,
)
TIME = re.compile(
    r"\s+(?:on|this|last|next|from|in|by|for)\s+(?:\d{1,2}\s+)?"
    r"(?:Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday|"
    r"January|February|March|April|May|June|July|August|September|October|November|December)"
    r"(?:['’]s)?(?:\s+\d{1,4}(?:,? \d{4})?)?(?:\s+(?:night|morning|evening|afternoon|local time))?$",
    re.I,
)
STOP = frozenset("VBG TO CC IN DT CDP RP POS MD PRP PRP$ WRB WDT WP WP$ EX HYPH : ,".split())
PROPER = frozenset({"NNP", "NNPS"})
AUX = frozenset({"aux", "auxpass", "neg", "advmod"})
NAME = re.compile(r"[A-Z][a-zA-Z]{1,15}$")
WEAK = frozenset(
    """is are was were set had has have added get got made did went came made do knows makes feel
remains stayed been played seen won beat scored named become becomes make plays will""".split()
)


def _safe(t: str) -> bool:
    return bool(t and not (SENSITIVE.search(t) or RISK.search(t) or BAD.search(t)))


def _is_name(tok):
    return (
        tok.tag in PROPER
        and tok.text.lower() not in TITLES
        and tok.text.upper() not in BORING
        and NAME.fullmatch(tok.text)
        and not tok.text.isupper()
    )


def name_links(sentences: list[Sentence], topic: str) -> dict[str, str]:
    """Require a whole two-part person name or an occurrence after a role."""
    links = defaultdict(Counter)
    known = set()
    for sentence in sentences:
        tokens = sentence.tokens
        for i in range(len(tokens) - 1):
            left, right = tokens[i : i + 2]
            if not (_is_name(left) and _is_name(right)) or left.text == right.text:
                continue
            if left.dep != "compound" or left.head != i + 1:
                continue
            if any(t.text.upper() in COUNTRIES | CITIES | STATES | BUSINESSES for t in (left, right)):
                continue
            if (i and _is_name(tokens[i - 1])) or (i + 2 < len(tokens) and _is_name(tokens[i + 2])):
                continue
            tag = left.entity == right.entity == "PERSON"
            role = i and LEADERS.fullmatch(tokens[i - 1].text)
            if not tag and not role:
                continue
            if role or (
                topic == "sports"
                and sentence.field == "body"
                and tag
                and (right.dep in {"nsubj", "dobj", "poss", "appos"} or left.dep == "nsubj")
            ):
                known.update((left.text.upper(), right.text.upper()))
            links[left.text.upper()][right.text] += 1
            links[right.text.upper()][left.text] += 1
    return {k: next(iter(c)) for k, c in links.items() if len(c) == 1 and k in known}


@dataclass(frozen=True, slots=True)
class Label:
    name: str
    relative: str
    quality: float


def _descriptor(sentence: Sentence, i: int, links: dict, topic: str, *, group=False) -> Label | None:
    token = sentence.tokens[i]
    word = token.text.upper()
    if word in links and group and token.tag == "NNP":
        return Label(links[word], "who", 0.92)
    if group:
        return None
    if word in COUNTRIES:
        return Label("Country", "that", 0.90)
    if word in CITIES and (topic != "sports" or not SPORT.search(sentence.text)):
        return Label("City", "that", 0.85)
    if word in STATES and topic != "sports":
        return Label("State", "that", 0.85)
    if word in CLUBS and topic == "sports" and SPORT.search(sentence.text):
        return Label("Team", "that", 0.84)
    if word in BUSINESSES and topic == "current_affairs":
        return Label("Company", "that", 0.88)
    return None


def _subjects(sentence: Sentence, links: dict, topic: str):
    words = sentence.tokens
    for i, tok in enumerate(words):
        if tok.dep not in {"nsubj", "nsubjpass"} or tok.tag not in PROPER or i > 5:
            continue
        if any(
            t.head == i and t.dep in {"cc", "conj", "relcl", "appos", "acl", "prep", "poss"}
            for t in words
        ):
            continue
        a = i
        while (
            a
            and words[a - 1].tag in PROPER
            and words[a - 1].dep == "compound"
            and words[a - 1].head == i
        ):
            a -= 1
        if a and any(w.text.lower() not in TITLES for w in words[:a]):
            continue
        if i == a:
            label = _descriptor(sentence, i, links, topic)
            if label:
                yield i, i, label
        elif a + 1 == i and links.get(tok.text.upper()) == words[a].text:
            for x in (a, i):
                label = _descriptor(sentence, x, links, topic, group=True)
                if label and label.name in (words[i].text, words[a].text):
                    yield x, i, label
        elif (
            i == 1
            and words[0].text.upper() in CITIES
            and tok.text.upper() in CLUBS
            and topic == "sports"
        ):
            yield i, i, Label(words[0].text + " team", "that", 0.92)


def _tails(sentence: Sentence, subject: int, *, sports: bool):
    """Keep a finite predicate and its complements. Trim only at clause boundaries."""
    words = sentence.tokens
    root = words[subject].head
    if root <= subject or words[root].dep != "ROOT" or not words[root].tag.startswith("VB"):
        return
    if any(
        t.dep in {"ccomp", "parataxis", "xcomp"} or (t.dep in {"nsubj", "nsubjpass"} and i != subject)
        for i, t in enumerate(words)
    ):
        return
    if words[root].lemma.lower() not in {
        "mark",
        "celebrate",
        "host",
        "defeat",
        "beat",
        "bowl",
        "win",
        "score",
        "take",
        "make",
        "hit",
        "release",
        "launch",
        "develop",
        "approve",
        "sign",
        "acquire",
        "receive",
        "open",
        "unveil",
        "offer",
        "sell",
        "produce",
        "ship",
        "build",
        "pass",
        "reach",
        "lead",
        "visit",
        "join",
        "pick",
        "announce",
        "retain",
        "clear",
        "back",
        "play",
        "help",
        "return",
        "fix",
        "publish",
    }:
        return
    if any(t.dep not in AUX for t in words[subject + 1 : root]):
        return
    if words[subject + 1].tag not in {"VBZ", "VBD", "VBP"}:
        return
    if (
        any(
            t.text.lower() in {"appointed", "named", "selected", "chosen", "elected", "ranked", "picked"}
            for t in words[subject + 1 : root + 1]
        )
        and sentence.field == "title"
    ):
        return
    if any(t.dep == "neg" for t in words):
        return
    if words[root].lemma.lower() in {
        "say",
        "tell",
        "hope",
        "seem",
        "appear",
        "hint",
        "mean",
        "expect",
        "deny",
    }:
        return
    start = subject + 1
    end = len(words)
    while end and words[end - 1].text in {".", "!"}:
        end -= 1
    # Scores can contain comma or dash tokens that normally end the clause.
    # Use absolute offsets because a sentence can start midway through a report.
    scores = (
        tuple(_SCORELINE.finditer(sentence.source, words[root].end, words[end - 1].end))
        if sports
        else ()
    )
    breaks = set()
    for i in range(root + 1, end):
        token = words[i]
        if any(s.start() <= token.start < s.end() for s in scores):
            continue
        if token.text in (",", ":", ";", "(", "[", "–", "—") or token.text.lower() in {
            "because",
            "although",
            "but",
            "as",
            "when",
            "if",
            "while",
            "which",
            "whereas",
            "saying",
            "unless",
            "though",
            "despite",
            "even",
            "where",
            "amid",
            "since",
            "with",
            "following",
            "before",
        }:
            breaks.add(i)
            break
        if token.dep == "cc" and any(w.dep == "conj" and w.head == root for w in words[i + 1 :]):
            breaks.add(i)
            break
    finish = min(breaks or {end})
    ends = [finish]
    for i in range(finish - 1, root + 2, -1):
        if words[i].text in {
            "after",
            "on",
            "in",
            "at",
            "for",
            "during",
            "including",
            "under",
            "against",
            "by",
        } and (words[i].dep == "prep" and words[i].head == root):
            ends.append(i)
    seen = set()
    for stop in ends:
        if stop - start < 3 or words[stop - 1].tag in STOP:
            continue
        if words[stop - 1].text.lower() in WEAK or words[stop - 1].text in ("-", "'", "/"):
            continue
        tail = TIME.sub("", sentence.phrase(start, stop)).strip()
        if tail in seen or AMBIGUOUS.search(tail) or not _safe(tail):
            continue
        seen.add(tail)
        if any(sym in tail for sym in '()[]"‘’“”') or len(tail.split()) < 3:
            continue
        # A dangling verb, generic statement or dependent fragment isn't a clue.
        if not any(
            w.tag in PROPER and w.text.upper() not in BORING and w.text in tail
            for w in words[root + 1 : stop]
        ):
            continue
        if tail.endswith((" as", " of", " by", " a", " an", " the", " to", " in", " per", " than")):
            continue
        if re.search(
            r"\b(?:still|also|will be|would|could|may|might|should|their|his|her|either|both) ", tail
        ):
            continue
        if re.match(
            r"(?:posts|names|proposed|needed|weeks?|wishes|seeks|looks|plans|set |is set|faces|aims)\b",
            tail,
        ):
            continue
        if stop < finish and words[stop].text in {"as", "against", "for", "by"}:
            continue
        if words[subject].text.upper() in COUNTRIES | CITIES | STATES | BUSINESSES | CLUBS and (
            words[start].tag == "VBP" or tail.startswith("were ")
        ):
            continue
        yield tail, stop < finish


_RIDDEN = re.compile(
    rf"\b(?P<first>{_PERSON}) (?P<last>{_PERSON}), ridden by "
    rf"(?P<rider>{_PERSON}(?: {_PERSON})?)(?=[,.]|$)"
)


def _mounts(article, links, out):
    """A horse may be tagged PERSON. Keep the jockey distinct from the mount."""
    if article["topic"] != "sports" or not re.search(r"\bhorses?\b", article["body"], re.I):
        return
    for text in _BREAK.split(article["body"]):
        for match in _RIDDEN.finditer(text):
            left, right, rider = match.groups()
            # Only accept a complete two-word name also named in the headline.
            if re.search(rf"\b{_PERSON} $", text[: match.start()]):
                continue
            if not re.search(rf"\b{left} {right}\b", article["title"]):
                continue
            for target, other, side in ((left, right, "Before"), (right, left, "After")):
                answer = target.upper()
                if links.get(answer) == other:
                    del links[answer]
                clue = f"{side} {other} in the name of the horse {rider} rode"
                if (
                    not _safe(text)
                    or _DOUBT.search(text)
                    or target.lower() in re.sub("[^a-z]", "", clue.lower())
                ):
                    continue
                out[answer].append({"rule": "mount", "clue": clue, "evidence": text, "quality": 0.90})


def proposals(article: dict, sentences: list[Sentence]):
    """Generate per-spelling alternatives from exactly one English sentence each."""
    links = name_links(sentences, article["topic"])
    out = defaultdict(list)
    _mounts(article, links, out)
    for s in sentences:
        if not _safe(s.text):
            continue
        for pos, subject, label in _subjects(s, links, article["topic"]):
            target = s.tokens[pos].text.upper()
            if label.relative == "who" and not matches_person(
                article["title"], article["body"], target, s.text
            ):
                continue
            for tail, trimmed in _tails(s, subject, sports=article["topic"] == "sports"):
                if omit_amount(article["title"], article["body"], tail):
                    continue
                if label.relative == "who" and (
                    re.search(r"\b" + re.escape(label.name) + r"\b", tail, re.IGNORECASE)
                    or s.tokens[subject].tag == "NNPS"
                    or s.tokens[subject].text.upper() in CLUBS
                ):
                    continue
                clue = f"{label.name} {label.relative} {tail}"
                if len(clue.split()) > 11 or target.lower() in re.sub("[^a-z]", "", clue.lower()):
                    continue
                out[target].append(
                    {
                        "rule": "named_subject" if label.relative == "who" else "typed_subject",
                        "clue": clue,
                        "evidence": s.text,
                        "quality": round(
                            label.quality - 0.05 * trimmed - 0.04 * (len(clue.split()) > 11), 3
                        ),
                    }
                )
    return out
