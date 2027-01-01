"""Draft short clues only when a local construction supplies the relation.

Each grammar yields (answer spelling, clue, rule, editorial priority). Keep the
entire supporting sentence so an editor can check scope, tense and direction.
The caller supplies eligible words and decides which drafts reach a puzzle.
"""

from __future__ import annotations

import re
from collections import defaultdict
from functools import lru_cache

from news.topics import SENSITIVE

from .categories import BUSINESSES, CITIES, CLUBS, COUNTRIES, STATES
from .terms import BORING, RISK

_PLACES = CITIES | COUNTRIES | STATES
_TEAMS = _PLACES | CLUBS
_BREAK = re.compile(r"\n+|(?<!\b[A-Z]\.)(?<!\bDr\.)(?<!\bMr\.)(?<=[.!?]) +(?=[A-Z])")
_DOUBT = re.compile(
    r"\b(?:if|might|could|would|may(?! \d)|perhaps|possibly|apparently|claim(?:s|ed)?|denie[ds]|denial|"
    r"false|fake|unlikely|unverified|unclear|unconfirmed|never|no|not(?! out\b)|"
    r"neither|rumou?rs?|doubt\w*|alleg\w*|predict\w*|hypothetical|fictional|affair)\b|n['’]t\b|\?",
    re.I,
)
_CAP = r"[A-Z][A-Za-z]{1,24}\b"
_PROPER = rf"{_CAP}(?: {_CAP}){{0,3}}"
_PERSON = r"[A-Z][a-z][a-zA-Z]{0,20}"
_NAME = rf"(?:(?:[A-Z]\.){{1,3}} {_PERSON}(?: {_PERSON}){{0,2}}|{_PERSON}(?: {_PERSON}){{1,2}})"
_FINISH = r"(?=$|[.,!]|['’]s\b| [a-z])"
_MONTH = r"(?:January|February|March|April|May|June|July|August|September|October|November|December)"
_DATE = rf"(?:{_MONTH} \d{{1,2}}|\d{{1,2}} {_MONTH})\b"
_NUMBER = r"(?:[1-9]\d*|one|two|three|four|five|six|seven|eight|nine|ten)"
_BLOCKED_SEATS = re.compile(r"\b(?:blocked[ -]seats?|seats? (?:were |are )?blocked)\b", re.I)
_SALES_CAVEAT = re.compile(
    r"\b(?:exclu(?:ding|des)|revised|disputed|different figures|trackers differ)\b", re.I
)
_MONEY = re.compile(r"[$₹€£]|\b(?:rs|usd|inr|rupees?|crores?|lakhs?|dollars?|euros?|pounds?)\b", re.I)


def _qualified_sales(title: str, body: str) -> bool:
    """A qualification elsewhere in the article can change the amount in a headline."""
    return any(_SALES_CAVEAT.search(s) or _BLOCKED_SEATS.search(s) for s in (title, body))


def omit_amount(title: str, body: str, text: str) -> bool:
    """Skip a monetary excerpt when blocked seats affect the reported amount."""
    return bool(_MONEY.search(text) and (_BLOCKED_SEATS.search(title) or _BLOCKED_SEATS.search(body)))


def _position(anchor, role, where):
    if "'s" in role:
        return f"{where} {anchor} in the name of {role}"
    return f"{where} {anchor} in the {role}'s name"


def _names(name, role, *, rule="role_name", quality=0.82, detail=""):
    """Signal which end of the printed name is required. Never expand initials."""
    first, *_, last = name.split()
    before, after = name.rsplit(" ", 1)[0], name.split(" ", 1)[1]
    if role:
        label = role[0].upper() + role[1:]
        direct = f"{label} {before}"
        if len(direct.split()) >= 4 and not before.endswith("."):
            yield last, direct, rule, quality
        else:
            yield last, _position(before, role, "After"), rule, quality
        if "." not in first:
            yield first, _position(after, role, "Before"), rule, quality
    else:
        yield last, f"{before} {detail}", rule, quality
        if "." not in first:
            yield first, f"{after} {detail}", rule, quality


_ROLE = (
    r"prime minister|chief minister|(?:union )?(?:home|railways?|finance|education|justice|"
    r"commerce|sports|health|defence|foreign|parliamentary affairs|external affairs) minister|"
    r"leader of (?:the )?opposition|minister|(?:district |party |state )?president(?: and COO)?|governor|"
    r"mayor|senator|MP|PM|CM|general secretary|"
    r"chief executive(?: officer)?|CEO|chairman|chairperson|co-?founder|founder|executive|"
    r"director|filmmaker|entrepreneur and producer|producer|actor|actress|singer|composer|author|writer|rapper|"
    r"head coach|bowling coach|batting coach|coach|captain|skipper|cricketer|"
    r"fast bowler|bowler|pacer|spinner|batter|batsman|all-?rounder|wicketkeeper|"
    r"goalkeeper|striker|midfielder|defender|footballer|quarterback|receiver|"
    r"defen[cs]eman|wrestler|boxer|shuttler|grandmaster|sprinter|archer|golfer|chief"
)
_BY_ROLE = re.compile(rf"(?<![\w-])(?P<role>(?i:{_ROLE})) (?P<name>{_NAME}){_FINISH}")
_QUALIFIER = re.compile(
    rf"(?:^| )(?P<status>(?i:former|acting|interim|deputy|ex) )?"
    rf"(?:(?P<org>{_PROPER})(?P<poss>['’]s)? )?(?:(?i:new) )?$"
)
_APPOSITION = re.compile(
    rf"^(?P<name>{_NAME}), (?:the |a |an )?(?P<former>former )?"
    rf"(?P<role>(?i:{_ROLE})) (?:of|for|at) (?:the )?(?P<org>{_PROPER}),"
)
_AFFILIATION = re.compile(
    rf"^(?P<name>{_NAME}), (?:the |a |an )?(?P<former>former )?"
    rf"(?P<org>{_PROPER})(?:['’]s)? (?P<role>(?i:{_ROLE})),"
)
_STOP = set("The A An On In As At His Her They He She It But For After While Since That".split())
_GENERIC = set(
    """
    founder co-founder cofounder chief executive governor mayor senator president chairman chairperson
    director actor actress singer producer writer author rapper minister MP CM CEO
""".split()
) | {"chief minister", "head coach", "general secretary", "leader of opposition"}
_NAME_BLOCK = set(
    """
    Minister Ministers Secretary Officer Executive Chief President Director Coach Captain Founder Finance
    Assembly Justice Election Board Manager Chairman Authority State News India Party Committee
""".split()
)
_PAIR = re.compile(rf"(?=(?<![\w.-])({_PERSON}) ({_PERSON})\b)")
_JOB = re.compile(_ROLE, re.I)
_PERSON_RULES = frozenset(
    {
        "role_name",
        "apposition",
        "team_lead",
        "batting",
        "bowling",
        "contract",
        "character",
        "cast",
        "performance",
    }
)


@lru_cache(maxsize=8)
def _shared_names(title, body):
    """Look for name parts with two different neighbours on the same side."""
    links = defaultdict(set)
    for left, right in _PAIR.findall(title + "\n" + body):
        if any(
            part in _STOP or part in _NAME_BLOCK or part.upper() in BORING or _JOB.fullmatch(part)
            for part in (left, right)
        ):
            continue
        pair = (left, right)
        links[left.upper(), "after"].add(pair)
        links[right.upper(), "before"].add(pair)
    return tuple((word, frozenset(pairs)) for (word, _), pairs in links.items() if len(pairs) > 1)


def matches_person(title: str, body: str, answer: str, evidence: str, *, people=None) -> bool:
    """On a name collision, require the same explicit pairing in title and evidence."""
    for word, pairs in _shared_names(title, body):
        if word != answer or (people is not None and len(pairs.intersection(people)) < 2):
            continue
        anchored = pairs.intersection(_PAIR.findall(title))
        if len(anchored) != 1 or anchored != pairs.intersection(_PAIR.findall(evidence)):
            return False
    return True


_VISIT = re.compile(
    rf"^(?:Prime Minister|Chief Minister|PM|CM|President) (?P<name>{_NAME}) will visit "
    rf"(?P<place>{_CAP}) on (?P<date>{_DATE})"
)
_TEAM_LEAD = re.compile(
    rf"^(?P<name>{_NAME}), who led (?P<org>{_CAP})['’]s (?P<area>[a-z-]+) team "
    rf"for (?P<years>{_NUMBER}) years?,"
)


def _roles(text):
    if visit := _VISIT.search(text):
        clue = f"Destination on {visit['name']}'s schedule for {visit['date']}"
        yield visit["place"], clue, "visit", 0.89
    if lead := _TEAM_LEAD.search(text):
        detail = f"who led {lead['org']}'s {lead['area']} team"
        yield from _names(lead["name"], "", detail=detail, rule="team_lead", quality=0.87)
    for match in _BY_ROLE.finditer(text):
        name, role = match["name"], match["role"]
        if _NAME_BLOCK.intersection(name.split()):
            continue
        prefix = text[: match.start()]
        qualifier = _QUALIFIER.search(prefix)
        org = (qualifier["org"] or "") if qualifier else ""
        status = (qualifier["status"] or "").lower() if qualifier else ""
        org = org.removeprefix("The ")
        if org and org.split()[0] in _STOP:
            continue
        if re.search(r"\b(?:vice|assistant|associate|joint|deputy|designate|ex)[ -]$", prefix, re.I):
            continue
        if org in {"Association", "Board", "Group", "Company", "Federation"}:
            continue
        if org and (qualifier["poss"] or (name.split()[0].endswith(".") and org.upper() in STATES)):
            org += "'s"
        label = role if role.isupper() else role.lower()
        label = label.replace(" and coo", " and COO")
        if not org and label in _GENERIC:
            continue
        if label.startswith("union "):
            label = label.capitalize()
        full = " ".join(part for part in (status.strip(), org, label) if part)
        yield from _names(name, full, quality=0.90 if org else 0.78)
        if org and not status and " " not in org:
            subject = org.removesuffix("'s")
            if label in ("prime minister", "PM") and subject.upper() in COUNTRIES:
                yield subject, f"Country with {name} as prime minister", "national_office", 0.90
            if label in ("chief minister", "CM") and subject.upper() in STATES:
                yield subject, f"State with {name} as chief minister", "state_office", 0.89
            if label in ("chief executive", "CEO", "chief executive officer", "co-founder"):
                kind = "Company" if subject.upper() in BUSINESSES else "Organisation"
                if subject.upper() not in _PLACES:
                    yield subject, f"{kind} with {name} as {label}", "company_role", 0.85
        if org and label.endswith("coach") and " " in org and not status and not org.endswith("'s"):
            yield "coach", f"Sideline job held by {name} with the {org}", "coach_job", 0.84
    for rule in (_APPOSITION, _AFFILIATION):
        match = rule.search(text)
        if match:
            role = f"{match['former'] or ''}{match['org']} {match['role']}"
            yield from _names(match["name"], role, rule="apposition", quality=0.89)


_EXPANSION = re.compile(
    rf"(?<![\w-])(?P<words>{_CAP}(?: (?:of |for |and |the |to )?{_CAP}){{2,5}}) "
    r"\((?P<short>[A-Z]{3,5})\)"
)
_BUY = re.compile(
    rf"^(?P<buyer>{_PROPER}) (?:later )?(?:has )?(?:bought|acquired) "
    rf"(?P<company>(?:the|his|her) company )?(?P<target>{_CAP})"
    r"(?: for (?P<price>[$₹][0-9,.]+ (?:million|billion|crore|lakh))(?: in cash)?)?(?=[,.]|$)"
)
_INDEX = re.compile(
    rf"\b(?:The |the )?(?P<index>{_CAP}) (?P<verb>rose|gained|fell|dropped|slid|jumped) "
    r"(?P<change>[\d,]+(?:\.\d+)?) points to (?P<level>[\d,]+(?:\.\d+)?)\b"
)
_BRAND = re.compile(rf"^(?P<owner>{_PROPER})['’]s (?P<type>[a-z-]+) brand (?P<name>{_CAP}){_FINISH}")
_LAUNCH = re.compile(
    rf"^(?:Actor )?(?P<owner>{_PROPER}) (?:has )?(?:launched|started|introduced) "
    rf"(?P<name>{_CAP}), (?:a|an) (?P<type>{_CAP} [a-z-]+ (?:brand|app|service|company|startup)),"
)


def _business(text):
    for match in _EXPANSION.finditer(text):
        short = match["short"]
        words = match["words"].removeprefix("The ")
        initials = "".join(word[0] for word in words.split() if word[0].isupper())
        if initials == short:
            yield short, f"{words}, in initials", "expansion", 0.75
    match = _BUY.search(text)
    if match and (match["company"] or text[match.end() :].startswith(", founded by ")):
        buyer, target = match["buyer"], match["target"]
        price = f" for {match['price']}" if match["price"] else ""
        priority = 0.92 if price else 0.79
        yield target, f"Company acquired by {buyer}{price}", "takeover", priority
        if " " not in buyer:
            cue = "Initials of " if buyer.isupper() else ""
            amount = f"{match['price']} " if price else ""
            yield buyer, f"{cue}{target}'s {amount}buyer", "takeover", priority
    for match in _INDEX.finditer(text):
        if match["index"] in {"Sensex", "Nifty", "Nasdaq"}:
            move = "up" if match["verb"] in {"rose", "gained", "jumped"} else "down"
            yield (
                match["index"],
                f"Index {move} {match['change']} points to {match['level']}",
                "market",
                0.88,
            )
    if brand := _BRAND.search(text):
        yield brand["name"], f"{brand['type'].capitalize()} brand of {brand['owner']}", "brand", 0.86
    if launch := _LAUNCH.search(text):
        yield launch["name"], f"{launch['type']} launched by {launch['owner']}", "launch", 0.89


_SIDE = rf"{_CAP}(?: (?:of |and )?{_CAP}){{0,3}}"
_RESULT = re.compile(
    rf"(?:^|, while | as |, and |, )(?:The |the )?(?P<win>{_SIDE})(?P<women> women)? "
    rf"(?:beat|defeated|edged) (?:the )?(?P<lose>{_SIDE})(?P<opponents> women)? "
    rf"(?P<margin>by {_NUMBER} (?:runs?|wickets?|goals?|points?)|\d{{1,3}}[-–]\d{{1,3}})\b"
)
_SPORT = re.compile(r"\b(squash|table tennis|hockey|football|basketball|badminton|volleyball)\b", re.I)
_INDIVIDUAL = re.compile(r"\b(?:boxer|boxing|singles|wrestling|wrestler|bouts?|\d+kg)\b", re.I)
_BAT = re.compile(
    rf"(?<![\w-])(?P<name>{_NAME}) (?:made|scored|hit|finished|ended on|was) "
    r"(?P<runs>[1-9]\d{0,2})(?: runs)? (?P<end>not out|off \d{1,3} balls)\b"
)
_BOWL = re.compile(
    rf"(?<![\w-])(?P<name>{_NAME}) took (?P<haul>{_NUMBER}) wickets? for "
    r"(?P<cost>\d{1,3}) runs\b"
)
_HUNDRED = re.compile(
    rf"(?<![\w-])(?P<name>{_NAME}) (?:made|scored|hit) an? (?P<balls>\d{{2,3}})-ball century\b"
)
_VENUE = re.compile(
    rf"^(?P<first>{_PROPER}) and (?P<second>{_PROPER}) (?:will play|are playing|play) "
    rf"the (?P<match>(?:first|second|third|fourth|fifth)(?: and final)? (?:ODI|Test|T20I)) in "
    rf"(?P<place>{_CAP}){_FINISH}"
)
_HOST = re.compile(
    rf"^(?:The )?(?P<league>{_PROPER}) leaders (?P<side>{_CAP}) (?:will )?host "
    rf"(?P<opponent>{_PROPER}){_FINISH}"
)
_CONTRACT = re.compile(
    rf"(?<![\w-])(?P<name>{_NAME}) (?:(?:left|retired from) (?:the )?{_PROPER} and )?"
    rf"(?:has )?signed a (?:{_NUMBER}-year )?(?P<kind>deal|contract) worth "
    rf"(?P<amount>[$₹][\d,.]+ (?:million|crore|lakh)) with (?:the )?"
    rf"(?:(?:{_PROPER}) (?:side|team) )?(?P<side>{_PROPER}){_FINISH}"
)
_FINAL = re.compile(
    rf"^ in the (?P<event>(?:(?:U-?\d{{2}}|Under-\d{{2}}) )?(?:(?:Women|Men)['’]s )?"
    rf"(?:{_CAP} ){{1,3}}(?:Cup|Trophy|League) (?:semi-?final|final))\b"
)
_LEAGUE = re.compile(
    rf"(?:^ in (?:the )?| on the (?:opening|first|final) day of (?:the )?)(?P<name>{_PROPER} League)\b"
)


def _sides(side, other, result):
    parts = side.split()
    if len(parts) == 1 and not side.isupper():
        yield side, f"Side that {result}", "sports_result", 0.94
    # A shared city or a plural nickname can distinguish clubs. A place name
    # alone, such as a two-word state, should never be split into two teams.
    elif len(parts) == 2 and (
        parts[0].upper() in CITIES
        or parts[1].upper() in CLUBS
        or (parts[1].endswith("s") and other.split()[-1].upper() in CLUBS)
    ):
        yield parts[-1], f"{parts[0]} side that {result}", "team_name", 0.86


def _sports(text):
    if (host := _HOST.search(text)) and host["side"].upper() in CLUBS:
        clue = f"{host['league']} leaders hosting {host['opponent']}"
        yield host["side"], clue, "league_fixture", 0.90
    for deal in _CONTRACT.finditer(text):
        if _NAME_BLOCK.intersection(deal["name"].split()):
            continue
        detail = f"whose {deal['side']} {deal['kind']} was worth {deal['amount']}"
        yield from _names(deal["name"], "", detail=detail, rule="contract", quality=0.94)
    if venue := _VENUE.search(text):
        clue = f"Venue for the {venue['match']} between {venue['first']} and {venue['second']}"
        yield venue["place"], clue, "venue", 0.90
    for match in _RESULT.finditer(text):
        winner, loser, margin = match["win"], match["lose"], match["margin"]
        if winner.split()[0] in _STOP or match["women"] or match["opponents"]:
            continue
        detail = re.split(r"[,;]", text[match.end() :], maxsplit=1)[0]
        if _INDIVIDUAL.search(text):
            continue
        sport = _SPORT.search(detail)
        team = winner.upper() in _TEAMS
        if (
            not sport
            and not team
            and not re.search(r"\b(?:run|wicket|goal)s?\b", margin)
            and not re.search(r"\b(?:League|club|team)\b", text, re.I)
        ):
            continue
        # A named league can distinguish otherwise opaque team nicknames.
        if (
            not margin.startswith("by ")
            and winner.endswith("s")
            and loser.endswith("s")
            and (league := _LEAGUE.search(text[match.end() :]))
        ):
            label = league["name"]
            yield loser.split()[-1], f"{label} side beaten {margin} by {winner}", "team_name", 0.92
            yield winner.split()[-1], f"{label} side that beat {loser} {margin}", "team_name", 0.92
            continue
        event = f" in {sport[0].lower()}" if sport else ""
        yield from _sides(winner, loser, f"beat {loser} {margin}{event}")
        if margin.startswith("by "):
            yield from _sides(loser, winner, f"lost to {winner} {margin}{event}")
        else:
            yield from _sides(loser, winner, f"was beaten {margin} by {winner}{event}")
        if sport and " " not in sport[0]:
            city = re.search(rf"\b[Cc]hampionships? in ({_CAP}){_FINISH}", detail)
            where = f" in {city[1]}" if city else ""
            yield sport[0], f"Sport in which {winner} beat {loser} {margin}{where}", "sport", 0.92
        if margin.endswith(" runs"):
            count = margin.split()[1]
            final = _FINAL.match(detail)
            result = f"{winner} won the {final['event']}" if final else f"{winner} beat {loser}"
            yield "runs", f"{result} by {count} of these", "run_margin", 0.85
    for match in _BAT.finditer(text):
        runs, end = match["runs"], match["end"]
        detail = f"who was unbeaten on {runs}" if end == "not out" else f"who made {runs} {end}"
        yield from _names(match["name"], "", detail=detail, rule="batting", quality=0.91)
    for match in _BOWL.finditer(text):
        detail = f"who took {match['haul']} for {match['cost']}"
        yield from _names(match["name"], "", detail=detail, rule="bowling", quality=0.93)
    for match in _HUNDRED.finditer(text):
        yield "century", f"Hundred hit by {match['name']} in {match['balls']} balls", "century", 0.93


_FILM = re.compile(
    rf"^(?P<owner>{_PROPER})['’]s (?P<genre>(?:\d{{4}} )?(?:action |gangster |romantic )?"
    rf"(?:film|comedy|thriller|drama|movie)) (?P<work>{_CAP}) (?P<rest>.+)"
)
_ADVANCE = re.compile(
    r"^(?:has )?(?P<verb>recorded|collected|crossed) (?P<amount>Rs [\d,.]+ (?:crore|lakh)) "
    r"in (?P<market>India )?(?P<kind>opening-day |gross )?advance bookings\b(?P<country> in India\b)?"
)
_DUE = re.compile(rf"\bahead of its (?P<date>{_DATE})(?:,? \d{{4}})? release(?=[.,]|$)")
_DIRECTED = re.compile(
    rf"^Directed by (?P<director>{_NAME}), (?P<work>{_CAP}) was released "
    rf"(?:in (?:theatres|cinemas) )?on (?P<date>{_DATE})(?=[.,]|$)"
)
_STAR = re.compile(rf"^(?P<work>{_PROPER}), starring (?P<person>{_NAME})(?=,| and )")
_CHARACTER = re.compile(rf"^(?P<name>{_NAME}) (?:returns as|plays) (?P<role>{_PROPER}){_FINISH}")
_STREAM = re.compile(
    rf"(?P<work>{_PROPER}) (?:will|is set to) (?:premiere|stream) on "
    rf"(?P<service>{_CAP}) (?:on|from) (?P<date>{_DATE})"
)
_SUBTITLE = re.compile(rf"^(?P<owner>{_CAP})['’]s (?P<main>{_CAP}): (?P<sub>{_CAP}) (?=[a-z])")
_GROSS = re.compile(
    rf"\b(?P<main>{_CAP}): (?P<sub>{_CAP}) has crossed (?:the )?(?P<amount>Rs [\d,.]+ crore)"
    r"(?: mark)? (?:in India|at the Indian box office) within (?P<days>[a-z]+) days"
)
_PART = re.compile(
    rf"(?P<work>{_CAP}): Part (?P<n>{_CAP}|\d+)(?:, directed by (?P<director>{_NAME}),"
    rf"| (?:will be )?on (?P<platform>{_CAP})\b)"
)
_FESTIVAL = re.compile(
    rf"(?:The |the )?(?P<days>{_NUMBER}-day )?(?P<name>{_CAP}) festival in (?P<city>{_PROPER}){_FINISH}"
)
_ACTIVITY = (
    r"(?:[a-z-]+ ){0,2}(?:screenings|talks|shows|workshops|concerts|readings|performances|exhibitions)"
)
_PROGRAMME = re.compile(
    rf"^(?: runs from [A-Za-z0-9 –-]{{1,40}},)? (?:with|featuring|includes|offers) "
    rf"({_ACTIVITY})(?:, | and )({_ACTIVITY})\b"
)
_FESTIVAL_DATE = re.compile(rf"^ (opened|began|concluded|ended) on (?:[A-Z][a-z]+day, )?({_DATE})")
_TRAILER = re.compile(
    rf"^The trailer (?:for|of) (?P<work>{_PROPER}(?: \d+)?) "
    rf"(?:is out|was released(?: on [A-Z][a-z]+day, (?P<day>{_DATE}))?)\b"
)
_SCREEN = re.compile(
    rf"the cast of (?P<work>{_CAP})(?:, including {_NAME},)? watched the film['’]s trailer "
    rf"(?:play )?on (?P<screen>{_PROPER}) in (?P<city>{_PROPER}){_FINISH}"
)
_SHORT = re.compile(rf"^(?P<work>{_PROPER}), a (?P<length>\d+)-minute (?:short )?film\b")
_LANGUAGE = (
    r"Assamese|Bengali|Bhojpuri|English|Gujarati|Hindi|Kannada|Konkani|Ladakhi|Malayalam|"
    r"Marathi|Odia|Punjabi|Tamil|Telugu|Tulu|Urdu"
)
_LANG_FILM = re.compile(
    rf"\b(?P<award>award-winning )?(?P<lang>{_LANGUAGE}) "
    rf"(?P<type>film|movie|family drama|romantic comedy|short film) (?P<work>{_PROPER}){_FINISH}"
)
_SHOWING = re.compile(rf"^ will be (?:shown|screened) at (?P<screen>{_PROPER}) in (?P<city>{_CAP})\b")
_PRAISE = re.compile(
    rf"^(?:Actor )?(?P<actor>{_NAME}) praised (?P<person>{_NAME})['’]s (?:work|performance) "
    rf"in (?P<film>the film )?(?P<work>{_CAP}){_FINISH}"
)
_FINALE = re.compile(
    rf"^(?:The )?(?P<first>{_CAP}) (?P<last>{_CAP}) \d+ (?:grand )?finale "
    rf"(?:will air )?on (?:[A-Z][a-z]+day, )?(?P<date>{_DATE})"
)
_LIVE_SCREENING = re.compile(
    rf"^(?P<venues>Cafes|Cinemas|Theatres|Restaurants)(?: and [a-z]+(?: [a-z]+)?)? in (?P<city>{_CAP}) "
    rf"(?:plan live screenings of|are preparing to screen) the (?P<show>{_PROPER} \d+) "
    r"(?:grand )?finale\b"
)


def _screenings(text):
    for film in _LANG_FILM.finditer(text):
        work, lang, genre = film["work"], film["lang"], film["type"]
        award = film["award"] or ""
        rest = text[film.end() :]
        release = re.match(rf" (?:will|to) release (?:in theatres )?on ({_DATE})", rest)
        if release:
            yield lang, f"Language of {work}, due out on {release[1]}", "language", 0.88
        if award:
            yield lang, f"Language of the {award}{genre} {work}", "language", 0.86
        if screen := _SHOWING.search(rest):
            venue = screen["screen"]
            clue = f"City set for {work} screenings at {venue}"
            if screen["city"].upper() in CITIES:
                yield screen["city"], clue, "screening_city", 0.89
            if " " not in work:
                yield work, f"{lang} {genre} set to screen at {venue}", "screening", 0.89
    if screen := _SCREEN.search(text):
        venue, work = screen["screen"], screen["work"]
        yield work, f"Film whose cast watched its trailer on {venue}", "screen_event", 0.93
        yield "trailer", f"{work} preview shown on {venue}", "screen_event", 0.91
        if screen["city"].upper() in CITIES:
            clue = f"City where the {work} cast saw its trailer on {venue}"
            yield screen["city"], clue, "screen_event", 0.93
    if short := _SHORT.search(text):
        clue = f"Medium of {short['work']}, a {short['length']}-minute short"
        yield "film", clue, "runtime", 0.83
    if (event := _LIVE_SCREENING.search(text)) and event["city"].upper() in CITIES:
        clue = f"City where {event['venues'].lower()} plan to screen the {event['show']} finale"
        yield event["city"], clue, "finale_city", 0.86
    if finale := _FINALE.search(text):
        detail = f"in the show with a {finale['date']} finale"
        yield finale["first"], f"Word before {finale['last']} {detail}", "show_title", 0.82
        yield finale["last"], f"Word after {finale['first']} {detail}", "show_title", 0.82


def _arts(text):
    yield from _screenings(text)
    if directed := _DIRECTED.search(text):
        clue = f"{directed['director']} film released on {directed['date']}"
        yield directed["work"], clue, "release", 0.91
    film = _FILM.search(text)
    if film:
        owner, genre, rest = film["owner"], film["genre"], film["rest"]
        label = f"{owner}'s {genre}"
        advance = _ADVANCE.search(rest)
        day = re.match(r"was in cinemas for its (\d+(?:st|nd|rd|th)) day\b", rest)
        revival = re.match(rf"will return to (?:theatres|cinemas) (?:worldwide )?on ({_DATE})", rest)
        if due := _DUE.search(rest):
            yield film["work"], f"{label} due out on {due['date']}", "release", 0.91
        if advance:
            verb = "over" if advance["verb"] == "crossed" else "at"
            kind = advance["kind"] or ""
            market = "Indian " if advance["market"] or advance["country"] else ""
            clue = f"{label} {verb} {advance['amount']} in {market}{kind}advance sales"
            yield film["work"], clue, "advance_sales", 0.89
        if day:
            yield film["work"], f"{label} on its {day[1]} day in cinemas", "cinema_run", 0.84
        if revival:
            yield film["work"], f"{label} due back in cinemas on {revival[1]}", "revival", 0.94
    star = _STAR.search(text)
    if star:
        work, name = star["work"], star["person"]
        yield from _names(name, f"{work} star", rule="cast", quality=0.91)
        date = re.search(rf"was released in theatres on ({_DATE})", text[star.end() :])
        if date and " " not in work:
            yield work, f"{name} film released on {date[1]}", "release", 0.91
    role = _CHARACTER.search(text)
    if role:
        detail = f"who plays {role['role']}"
        yield from _names(role["name"], "", detail=detail, rule="character", quality=0.89)
    if (praise := _PRAISE.search(text)) and (praise["film"] or "trailer" in text[praise.end() :]):
        person, work, actor = praise["person"], praise["work"], praise["actor"]
        detail = f"who drew {actor}'s praise for {work}"
        yield from _names(person, "", detail=detail, rule="performance", quality=0.90)
        detail = f"who praised {person}'s work in {work}"
        yield from _names(actor, "", detail=detail, rule="performance", quality=0.89)
        yield work, f"Film that drew {actor}'s praise for {person}", "performance", 0.90
    stream = _STREAM.search(text)
    if stream:
        clue = f"Streaming service set to carry {stream['work']} on {stream['date']}"
        yield stream["service"], clue, "streaming", 0.89
    subtitle = _SUBTITLE.search(text)
    if subtitle:
        owner, main, sub = subtitle["owner"], subtitle["main"], subtitle["sub"]
        yield sub, f"Subtitle of {owner}'s {main} release", "subtitle", 0.86
        yield main, f"First word of {owner}'s film title ending in {sub}", "series_title", 0.83
    if gross := _GROSS.search(text):
        main, sub, amount = gross["main"], gross["sub"], gross["amount"]
        yield sub, f"Subtitle of the {main} film that crossed {amount} in India", "box_office", 0.90
        yield main, f"Word before {sub} in a film crossing {amount} in India", "box_office", 0.89
    for match in _PART.finditer(text):
        label = f"Title with Part {match['n']}"
        detail = f"directed by {match['director']}" if match["director"] else f"on {match['platform']}"
        if match["platform"] and "as a rental title" in text[match.end() :]:
            detail = "for rent " + detail
        yield match["work"], f"{label} {detail}", "part_title", 0.86
    festival = _FESTIVAL.search(text)
    if festival:
        name, city = festival["name"], festival["city"]
        rest = text[festival.end() :]
        if programme := _PROGRAMME.match(rest):
            clue = f"{city} festival with {programme[1]} and {programme[2]}"
            yield name, clue, "festival", 0.90
        elif days := festival["days"]:
            clue = f"{days.capitalize()}festival in {city}"
            if when := _FESTIVAL_DATE.match(rest):
                clue += f" that {when[1]} on {when[2]}"
            yield name, clue, "festival", 0.80
        if city.upper() in CITIES:
            yield city, f"City hosting the {name} festival", "festival_city", 0.78
    trailer = _TRAILER.search(text)
    if trailer:
        date = f" released on {trailer['day']}" if trailer["day"] else ""
        yield "trailer", f"Film preview{date} for {trailer['work']}", "trailer", 0.88 if date else 0.74


@lru_cache(maxsize=8)
def _extract(title, body, topic):
    """Process a story once across adjacent calls. Cache only immutable strings and tuples."""
    patterns = [_roles, _business]
    if topic == "sports":
        patterns.append(_sports)
    if topic == "entertainment":
        patterns.append(_arts)
    drafts = []
    for text in dict.fromkeys((title, *_BREAK.split(body))):
        if not text or _DOUBT.search(text) or RISK.search(text) or SENSITIVE.search(text):
            continue
        for generate in patterns:
            for word, clue, rule, quality in generate(text):
                if rule in {"advance_sales", "box_office"} and _qualified_sales(title, body):
                    continue
                if rule in _PERSON_RULES and not matches_person(title, body, word.upper(), text):
                    continue
                if rule == "company_role" and topic != "current_affairs":
                    continue
                if not 4 <= len(clue.split()) <= 14 or len(clue) >= 100:
                    continue
                if word.upper() in re.sub("[^A-Z]", "", clue.upper()):
                    continue
                drafts.append((word.upper(), clue, rule, text, quality))
    return tuple(drafts)


def propose(article: dict, entry: dict) -> list[dict]:
    """Return distinct drafts with the best-supported wording first, or abstain."""
    drafts = _extract(article["title"], article["body"], article["topic"])
    result = {}
    for word, clue, rule, evidence, quality in drafts:
        if word != entry["answer"]:
            continue
        if entry["kind"] == "abbreviation" and "initials" not in clue.lower():
            continue
        if any(other != word and candidate == clue for other, candidate, *_ in drafts):
            continue
        if clue not in result or quality > result[clue]["quality"]:
            result[clue] = {"clue": clue, "rule": rule, "evidence": evidence, "quality": quality}
    return sorted(result.values(), key=lambda row: (-row["quality"], row["clue"]))
