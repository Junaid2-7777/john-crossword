"""Short definitions for reported financial, service and product relationships.

Each rule requires one source sentence. Bind an amount to its qualifier, subject
and action. A target size is different from the sum a company has raised.
"""

from __future__ import annotations

import re
from functools import lru_cache

from news.topics import SENSITIVE

from .brieffacts import _CASH, _SKIP, _VALUE
from .categories import STATES
from .patterns import _BREAK, _CAP, _DOUBT, _PROPER
from .terms import RISK

_OPEN = r"^(?:The )?"
_THING = r"[A-Z][A-Za-z]{2,17}\b"
_QUALIFIER = r"(?:(?:about|around|nearly|over|at least|more than|less than|up to) )?"
_MONEY = rf"{_QUALIFIER}{_CASH}"
_FINANCIAL = re.compile(
    r"\b(?:conflicting|figures? differ|sources? differ|inconsistent|unverified|"
    r"revised|disputed|according to estimates|stale|fake|denied)\b",
    re.I,
)

# Preserve the exact stage name and lead investor. Avoid incomplete names.
_ROUND = re.compile(
    rf"{_OPEN}(?P<firm>{_THING}) (?:has )?(?:raised|secured) (?P<amount>{_MONEY}) "
    rf"in (?:its|a|an) (?P<stage>(?:(?:pre-)?Series [A-Z]|seed|pre-seed|growth|bridge)"
    rf"(?: funding)?) round led by (?P<investor>{_PROPER})(?=[.,]|$)"
)
_FUND = re.compile(
    rf"{_OPEN}(?P<firm>{_THING}) (?P<suffix>Ventures|Capital|Partners|Investments|Advisors) "
    rf"(?:has )?(?:launched|opened) (?:its|a) (?P<num>first|second|third|fourth|fifth) "
    rf"(?P<type>(?:venture|investment|technology|infrastructure|credit|equity|growth) )?"
    rf"fund with a target (?:corpus|size) of (?P<amount>{_MONEY})(?=[.,]|$)"
)
_CLOSED = re.compile(
    rf"{_OPEN}(?P<firm>{_THING}) (?P<suffix>AMC|Capital|Investments|Ventures|Partners) "
    rf"(?:has )?closed its (?P<num>first|second|third|fourth|fifth) "
    rf"(?P<type>private (?:credit|equity)|venture|infrastructure|debt|real estate) "
    rf"fund at (?P<amount>{_MONEY})(?=[.,]|$)"
)
_DEMAND = re.compile(
    rf"{_OPEN}(?P<issuer>{_THING})"
    rf"(?: (?:Technologies|Enterprises|Industries|Motors|Services|Systems|Holdings|Solutions|Labs))?"
    rf"['’]s? (?:IPO|initial public offering) closed with "
    rf"(?P<times>{_QUALIFIER}{_VALUE}) times subscription\b"
)
_OFFER = re.compile(
    rf"{_OPEN}(?P<brand>{_THING}) (?P<suffix>India|Microfin|Technologies|LabTech|Motors|Bank|Finance)"
    rf"(?: Ltd| Limited)?(?:['’]s)? "
    rf"(?:(?:opened|launched) its )?(?P<amount>{_MONEY}) (?P<type>IPO|offer for sale|initial public offering)"
    rf"(?= (?:opened|opens|closed|on)\b)"
)
_AGREEMENT = re.compile(
    rf"{_OPEN}(?P<state>{_THING}) (?:has )?signed (?:an? |the )?(?P<type>agreement|MoU|contract|pact) "
    rf"with (?P<partner>(?:the )?{_PROPER}) for (?P<project>[a-z -]{{4,48}}? "
    rf"(?:works|development|construction|services|programme|project|network|upgrades|training))(?=\.|$)"
)
_PROPOSE = re.compile(
    r"^(?P<group>[A-Z]{3,5}) (?i:proposes) (?P<plan>[A-Za-z0-9][A-Za-z0-9 '-]{14,70})$"
)
_PROPOSAL_STOP = re.compile(
    r"\b(?:says?|calls?|according|will|to do|has|after|amid|as|today|its|they|against|how|what)\b|"
    r"\b(?:of|for|the|at|to|and|by|on|a|or|in)$",
    re.I,
)


def _business(text):
    if m := _ROUND.match(text):
        subject, amount = m["firm"], m["amount"]
        stage, investor = m["stage"].removesuffix(" funding"), m["investor"]
        yield subject, f"Recipient of {amount} in a {stage} round led by {investor}", "funding_round"
    if m := _FUND.match(text):
        kind = m["type"] or ""
        yield (
            m["firm"],
            f"Name before {m['suffix']} on a {m['num']} {kind}fund targeting {m['amount']}",
            "fund_target",
        )
    if m := _CLOSED.match(text):
        yield (
            m["firm"],
            f"Before {m['suffix']} on a {m['type']} fund closed at {m['amount']}",
            "fund_close",
        )
    if m := _DEMAND.match(text):
        yield m["issuer"], f"IPO issuer with {m['times']} times subscription", "offer_demand"
    if m := _OFFER.match(text):
        product = "IPO" if m["type"] == "initial public offering" else m["type"]
        yield m["brand"], f"Name before {m['suffix']} on the {m['amount']} {product}", "public_offer"
    if (m := _AGREEMENT.match(text)) and m["state"].upper() in STATES:
        yield (
            m["state"],
            f"State signing {'an' if m['type'] in {'agreement', 'MoU'} else 'a'} {m['type']} "
            f"with {m['partner']} for {m['project']}",
            "state_agreement",
        )


_RECOVERY = re.compile(
    rf"{_OPEN}(?P<client>{_THING}) (?:said|reported) (?:that )?its "
    rf"(?P<services>operations|systems|services|flights) (?:were|are) back to normal after "
    rf"(?:an? |the )?(?P<provider>{_THING}) (?P<product>{_THING}) "
    rf"(?P<kind>cloud|network|payments|software) outage\b"
)
_INTRODUCTION = re.compile(
    rf"{_OPEN}(?P<maker>{_THING}) (?:has )?(?:unveiled|introduced|launched) (?P<label>{_THING}), "
    rf"(?:its |a )(?:new )?(?P<type>[a-z -]{{3,30}}?) brand, with (?P<items>{_PROPER}|"
    rf"(?:one|two|three|four|five|six|\d+) {_CAP} [a-z ]{{3,28}})(?=\.|$)"
)
_TRIAL = re.compile(
    rf"{_OPEN}(?P<agency>{_THING}) (?:has )?launched a trial version of (?P<service>{_PROPER}) "
    rf"on (?:the )?(?P<site>{_PROPER}) (?P<kind>marketplace|platform|portal)(?=\.|$)"
)


def _services(text):
    if m := _RECOVERY.match(text):
        product = f"{m['provider']} {m['product']}"
        yield (
            m["client"],
            f"Company reporting normal {m['services']} after a {product} outage",
            "service_recovery",
        )
        yield (
            m["product"],
            f"{m['provider']} {m['kind']} service in {m['client']}'s outage update",
            "service_name",
        )
    if m := _INTRODUCTION.match(text):
        subject, brand = m["maker"], m["label"]
        yield subject, f"Company behind {brand}, a {m['type']} brand", "brand_launch"
        yield brand, f"{subject}'s {m['type']} brand launched with {m['items']}", "brand_launch"
    if m := _TRIAL.match(text):
        yield (
            m["agency"],
            f"Group piloting {m['service']} on the {m['site']} {m['kind']}",
            "service_trial",
        )


@lru_cache(maxsize=8)
def _extract(topic, title, body):
    drafts = []
    if topic not in {"sports", "current_affairs"}:
        return ()
    for text in dict.fromkeys((title, *_BREAK.split(body))):
        if not text or any(pattern.search(text) for pattern in (_DOUBT, _SKIP, SENSITIVE, RISK)):
            continue
        if text == title and (m := _PROPOSE.fullmatch(text)) and not _PROPOSAL_STOP.search(m["plan"]):
            # Preserve names and acronyms. A comparative modifying "rules" and
            # a numerical limit are also unambiguous in a title-cased proposal.
            common = set(re.findall(r"\b[a-z]+\b", body))
            plan = " ".join(
                w.lower() if w.istitle() and w.lower() in common else w for w in m["plan"].split()
            )
            plan = re.sub(
                r"(?i)^(easier|tighter|stricter|new|simpler) (rules|norms)\b",
                lambda match: match[0].lower(),
                plan,
            )
            plan = re.sub(
                r"(?i)^(higher|lower) (?=Rs \d+ (?:lakh|crore) limit\b)",
                lambda match: "a " + match[0].lower(),
                plan,
            )
            plan = re.sub(
                r" limit for (?!the |a |an )((?:[a-z]+ ){1,3})[Ll]abel$",
                r" limit for the \1label",
                plan,
            )
            drafts.append((m["group"], f"Group proposing {plan} (abbr.)", "proposal", text))
        if topic == "current_affairs":
            drafts.extend((*row, text) for row in _services(text))
            if not _FINANCIAL.search(body):
                drafts.extend((*row, text) for row in _business(text))
    return tuple(drafts)


def propose(article: dict, entry: dict) -> list[dict]:
    """Only a matching, supported candidate can turn an extracted fact into a clue."""
    rows = _extract(article["topic"], article["title"], article["body"])
    result = []
    for word, clue, rule, evidence in rows:
        if word.upper() != entry["answer"] or any(
            other.upper() != word.upper() and hint == clue for other, hint, *_ in rows
        ):
            continue
        if entry["kind"] == "abbreviation" and "(abbr.)" not in clue:
            clue += " (in caps)" if rule == "brand_launch" else " (abbr.)"
        if not 4 <= len(clue.split()) <= 14 or len(clue) >= 100:
            continue
        if word.lower() in re.sub("[^a-z]", "", clue.lower()):
            continue
        result.append(
            {
                "clue": clue,
                "rule": rule,
                "evidence": evidence,
                "quality": 0.89 if "Name before" not in clue else 0.79,
            }
        )
    return result
