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
        archery archers baseball softball ufc mma wnba goalie wicketkeeper
        wicketkeeping wicket-keeper weightlifting shot-put sprinter horse-racing
        equestrian cycling marathon gymnasts gymnastics swimmers swimming
        assists rebounds kicker injured-reserve touchdown touchdowns knockout
        linebacker cornerback fullback midfielder batsmen jockey
        defensive-coordinator offensive-coordinator defensive-line head-coach
        formula-e racing sports-federation football-federation cricket-board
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
        concerts musicals theatre tv-series drama sitcoms comedy vocals
        playback-singer director-producer documentary quiz-show game-show
        reality-show tv-host streamer streamers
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
        voters bypoll bypolls legislative election-commission political-party
        legislatures legislature parliamentarian aiadmk dmk samajwadi shiv-sena
        communist parliamentarians passes-bill security-council g20 brics g7
        annual-budget employment loans currency forex bullion real-estate
        gold-prices gold-rates silver-prices mergers ipos securities lending
        fintech savings-accounts fixed-deposits trade-pact monetary co-founder
        electronics semiconductor semiconductors wearable wearables
        quantum-computing console consoles youth-wing
    """,
}
TERMS = {name: frozenset(group.split()) for name, group in LEXICON.items()}
# A source credit such as "NDTV Sports reported" describes who wrote the
# article. Remove publisher-like phrases only in the classifier's body copy.
_OUTLET = re.compile(
    r"\b(?:[A-Z]{2,10}\d* (?:Profit|Sports|Tech|Entertainment|Business|Digital)|"
    r"(?:Economic|Business|Sports|Tech) (?:Times|Today|Standard|Post|News|Daily|Now|Review|Herald)|"
    r"(?:[A-Z][a-z]+ ){1,3}(?:Sports|Business|Tech) Desk)\b"
)
_AMBIGUOUS = {
    "sports": {
        "goals",
        "goal",
        "coach",
        "race",
        "matches",
        "match",
        "penalty",
        "rebounds",
        "assists",
        "racing",
        "league",
        "century",
        "stadium",
    },
    "entertainment": {"director", "producer", "band"},
}
_GAME = frozenset(
    """
    roster game bench midfielder scoring playoff won matchday fixtures injury scored
    home-run gallops standings points game-winning win streak track-work
    """.split()
)
_PRODUCTION = frozenset(
    """
    cinemas box-office concert concerts films cinema movie film movies
    song music album composer singer screenplay ott bigg-boss episode game-show quiz-show reality-show
    """.split()
)
# At a general desk a term repeated throughout one story can otherwise earn
# full access on its own. Check the surrounding meaning before counting it.
_FINANCE = frozenset(
    """
    trade-deal trade-pact trade-agreement trade-agreements trade-talks trade-policy
    trade-union trade-deficit trade-ties trade-tariffs trade-negotiations trade-war
    merchandise exports imports export tariffs tariff bilateral foreign-trade
    global-trade international-trade free-trade traders market markets trading
    stocks stock dividend investors price prices equity shares-rise shares-fall
    percent crore stock-exchange ipo rupee bse nse investment
    """.split()
)
_PLAYERS = frozenset(
    """
    scores scored goals scoreboard wicket unbeaten wickets batsman cricket-match
    toss innings matchday fixtures playoff playoffs semifinal semi-final finals
    wins-title win-title home-run standings touchdown hat-trick tournament
    """.split()
)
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
    heading = keywords(title)
    text = _OUTLET.sub(lambda m: " " * len(m.group()), body)
    lead, report = keywords(text[:360]), keywords(text)
    desk = EDITORIAL.get(section)
    # A train coach, a career goal or an executive director requires separate
    # supporting evidence to justify full access outside a specialist section.
    opening = heading | lead
    for subject, weak in _AMBIGUOUS.items():
        if subject == "sports" and opening & _PLAYERS:
            weak = weak - {"century", "league", "stadium"}
        if desk != subject and not (heading | lead) & (TERMS[subject] - weak):
            heading -= weak
            lead -= weak
            report -= weak
    skip = set()
    if opening & {"photo", "photos", "instagram", "selfie", "selfies"}:
        skip.add("shares")
    if desk != "current_affairs":
        if not opening & _FINANCE:
            skip.update(("trade", "shares"))
        if opening & {"camera-trap", "camera-traps", "cctv", "security-camera", "security-cameras"}:
            skip.add("camera")
    if (
        desk != "sports"
        and opening & {"swimming-pool", "swimming-pools"}
        and not opening & (_PLAYERS | (TERMS["sports"] - _AMBIGUOUS["sports"] - {"swimming"}))
    ):
        skip.add("swimming")
    for words in heading, lead, report:
        words -= skip

    scores = {}
    for subject, terms in TERMS.items():
        scores[subject] = (
            3 * len(heading & terms) + 2 * len(lead & terms) + len(report & terms) + int(desk == subject)
        )
    # A concert can have a clash with a summit. A film can report earnings.
    # A production cue corroborated by its desk counts as one more lead term.
    if desk == "entertainment" and (heading | lead) & _PRODUCTION:
        # A guest athlete on a running TV show does not turn the report into a match report.
        scores[desk] += 2 + int(bool(opening & {"host", "contestant", "episode", "audience"}))
    best = max(scores, key=scores.get)
    signal = (heading | lead) & TERMS[best]
    if not signal or scores[best] < 4:
        creators = {"streamer", "streamers"}
        personalities = heading & creators
        if opening & {"livestream", "twitch", "youtube"}:
            personalities |= lead & creators
        if personalities:
            return "entertainment", sorted(personalities)
        # A specialist desk needs more evidence because both desks also carry
        # general-interest wire stories.
        if desk not in _AMBIGUOUS:
            return "other", []
        best = desk
        signal = (heading | report) & (TERMS[desk] - _AMBIGUOUS[desk])
        if desk == "sports":
            games = (heading | lead) & _GAME
            if not games and len(signal) < 2:
                return "other", []
            signal |= games
        if not signal:
            return "other", []
    elif sum(value == scores[best] for value in scores.values()) != 1:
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
