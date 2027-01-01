"""Topic and event decisions are made before clues exist, never from player scores."""

from __future__ import annotations

import collections
import math
import re
from itertools import combinations, pairwise

CORE = ("sports", "entertainment", "current_affairs")
EDITORIAL = {
    "India Sport": CORE[0],
    "World Sport": CORE[0],
    "Entertainment": CORE[1],
    "Tech": CORE[2],
    "Business": CORE[2],
}

# A publisher's shelf is only a tie-breaker. Team owners sometimes appear on the
# business desk, and a consumer-goods acquisition ran in an entertainment feed.
LEXICON = {
    "sports": """
        sport sports athlete athletes athletics cricket cricketer cricketers ipl wpl psl
        ranji odi odis t20 t20i t20is bcci icc test-match wicket wickets innings overs
        batting bowling bowler batsman batter batters captain spinner century pacer
        seamer stadium football premier-league fifa footballer footballers league
        liverpool manchester uefa champions-league defender goalkeeper laliga la-liga
        striker epl soccer arsenal barcelona coach tournament playoffs nba nhl
        nfl wwe wrestling wrestlers wrestler superbowl quarterback tennis atp wta
        bowled fielder goal goals penalty skating squash volleyball weightlifter
        rugby snooker darts pro-bowl hat-trick ispl super-bowl laliga
        badminton basketball hockey boxing golf kabaddi chess grandmaster rugby
        grand-prix motorsport race formula-one f1 olympic olympics world-cup
        medal medallist medals champion semifinal semi-final championship squad
        dhoni kohli rohit ronaldo messi rcb csk mumbai-indians match matches
    """,
    "entertainment": """
        film films actor actress actors actresses starring starrer cinema cinemas
        cinephiles cinematic director filmmaker filmmakers movie movies theatres
        theatrical box-office boxoffice bollywood hollywood tollywood kollywood
        trailer teaser netflix prime-video disney streaming ott marvel oscars
        emmys grammys grammy oscar bafta episode sitcom tv-show television
        music song songs singer singers concert album musician musicians
        composer soundtrack rapper band vocalist celebrity celebrities
        screenwriter producer comedian bigg-boss showbiz superstar entertainment
        debutant screenplay superstar amazon-prime zee5 jiohotstar doomsday
    """,
    "current_affairs": """
        economy economic finance company companies banking bank banks investment
        investors earnings revenue quarter quarterly profit ipo stock stocks bse
        shares dividend rbi sebi nse sensex nifty interest-rates equity merger
        acquisition stake valuation gst tax taxes tariff tariffs exporter imports
        trade startup startups business inflation gdp rupee e-commerce exports
        smartphone phone phones smartphones iphone android ipad laptop camera
        app apps software app-store hardware gadgets chipset processor chips
        electric-vehicle robotics chatgpt gemini artificial-intelligence ai
        technology tech openai microsoft google samsung whatsapp apple macbook
        claude anthropic meta snapchat bitcoin cryptocurrency blockchain snapdragon
        telecom gaming chip chatbot startups gpu processor browser cyber
        internet telecommunications satellite isro nasa digital data-centre
        parliament election elections congress bjp mla mps cabinet government
        prime-minister political politics opposition minister assembly ministers
        electoral lok-sabha rajya-sabha policy legislation president senate
        constitution diplomatic diplomacy summit budget regulator coalition
        municipal-corporation regulations legislator campaign policies governor
        airline airlines contract shipping costs buyers acquisitions adani hire
        corporate corporation deals hires merger ceo workforce sales marketing
    """,
}
TERMS = {name: frozenset(group.split()) for name, group in LEXICON.items()}
NEUTRAL = frozenset(
    {
        "new",
        "more",
        "when",
        "from",
        "into",
        "today",
        "after",
        "before",
        "under",
        "over",
        "india",
        "indian",
        "this",
        "that",
        "with",
        "than",
        "some",
        "other",
        "year",
        "first",
        "says",
        "said",
        "will",
        "about",
        "next",
        "have",
        "news",
        "2026",
        "2027",
        "last",
        "what",
        "their",
        "here",
        "ahead",
        "report",
        "reports",
        "prices",
        "time",
        "crore",
        "there",
        "would",
        "could",
        "where",
        "including",
        "also",
        "were",
        "between",
        "which",
        "indias",
        "amid",
        "goes",
        "week",
        "official",
        "starts",
        "second",
        "million",
        "live",
    }
)
SENSITIVE = re.compile(
    r"\b(?:murders?|murdered|rapes?|raped|molest\w*|abuse[ds]?|shootings?|terror\w*|"
    r"died|suicides?|killed|fatal\w*|dead|death\w*|explosion|bloodshed|slain|casualt\w*|"
    r"assault\w*|assassin\w*|kidnap\w*|sex\w*|obituary|traged\w*|hostage\w*|victim\w*|"
    r"hate crime|arrest\w*|missing child|fraud\w*|bomb\w*|drug\w*|allegation\w*|"
    r"accused|underage|homicide|hospitalised|injuries|arson|violence|bribery|scam\w*|"
    r"genocide|missile\w*|airstrikes?|trafficking|manslaughter|clashes|convicted|"
    r"gunfire|firing shots|harass\w*|extort\w*|shootout|brutal\w*|abduct\w*|"
    r"detained|detention|riot\w*|prison\w*|inmate\w*|jail\w*)\b",
    re.I,
)


def keywords(text: str) -> set[str]:
    words = re.findall(r"[a-z0-9]+", text.lower())
    return set(words) | {a + "-" + b for a, b in pairwise(words)}


def topic(title: str, body: str, section: str) -> tuple[str, list[str]]:
    heading, lead, report = keywords(title), keywords(body[:360]), keywords(body)
    scores = {}
    for subject, terms in TERMS.items():
        scores[subject] = (
            3 * len(heading & terms)
            + 2 * len(lead & terms)
            + len(report & terms)
            + int(EDITORIAL.get(section) == subject)
        )
    best = max(scores, key=scores.get)
    signal = (heading | lead) & TERMS[best]
    if section == "Entertainment" and scores[best] < 5:
        return CORE[1], ["entertainment desk"]
    if not signal or scores[best] < 4:
        return "other", []
    if len([v for v in scores.values() if v == scores[best]]) != 1:
        return "other", []
    return best, sorted(signal, key=lambda x: (x not in heading, -len(x), x))[:5]


def terms(text: str) -> set[str]:
    return set(re.findall(r"[a-z0-9]{4,}", text.lower())) - NEUTRAL


def deduplicate(rows: list[dict]) -> list[dict]:
    """One report per event, matching shared references or weighted name overlap.

    Greedy retention favors corroboration and fuller reporting. Each removed
    event has a retained neighbor, avoiding transitive mega-clusters.
    """
    heads = [terms(a["title"]) for a in rows]
    leads = [terms(a["body"][:320]) for a in rows]
    where = collections.defaultdict(list)
    sources = collections.defaultdict(list)
    for i, article in enumerate(rows):
        for term in heads[i]:
            where[term].append(i)
        for url in article["citations"]:
            sources[url].append(i)
    weights = {w: math.log1p(len(rows) / len(group)) for w, group in where.items()}
    pairs = collections.Counter(pair for group in where.values() for pair in combinations(group, 2))
    linked = {pair for group in sources.values() for pair in combinations(group, 2)}
    for (i, j), count in pairs.items():
        if count < 2:
            continue
        left, right = heads[i], heads[j]
        overlap = math.fsum(weights[k] for k in sorted(left & right))
        smaller = min(math.fsum(weights[k] for k in sorted(s)) for s in (left, right))
        support = len(leads[i] & leads[j]) / max(1, min(len(leads[i]), len(leads[j])))
        if smaller and (overlap / smaller >= 0.73 or (overlap / smaller >= 0.40 and support >= 0.30)):
            linked.add((i, j))
    neighbors = collections.defaultdict(set)
    for i, j in linked:
        neighbors[i].add(j)
        neighbors[j].add(i)
    order = sorted(
        range(len(rows)),
        key=lambda i: (
            rows[i]["topic"] == "other",
            -len(rows[i]["citations"]),
            -min(250, len(rows[i]["body"].split())),
            rows[i]["id"],
        ),
    )
    removed = set()
    kept = []
    for i in order:
        if i not in removed:
            kept.append(rows[i])
            removed.update(neighbors[i])
    return sorted(kept, key=lambda row: row["id"])
