"""Clues for events, their locations and their participants from one sentence."""

from __future__ import annotations

import re
from functools import lru_cache

from news.topics import CORE, SENSITIVE

from .brieffacts import _RESCHEDULE
from .categories import CITIES, COUNTRIES, STATES
from .patterns import _BREAK, _CAP, _DATE, _DOUBT, _MONTH, _NAME, _NUMBER, _PROPER
from .terms import BORING, RISK

_UNCERTAIN = re.compile(
    r"\b(?:alleg\w*|apparently|speculat\w*|uncertain|plans? scrapped|tipped|expected|"
    r"unconfirmed|postponed|cancelled|canceled|suspended|disputed|provisional|proposed)\b",
    re.I,
)
_SCHEDULE_CHANGE = re.compile(
    r"\b(?:cancel(?:led|ed|lation)|postponed|relocated|called off|scrapped|suspended|"
    r"venue changed?|(?:venue|event|match|series|game|card|tournament|auction|draft|cup|"
    r"games|championships|final|concert|show|performance) (?:was |were |has been )?moved "
    rf"(?:to|from) (?!{_MONTH}\b)(?-i:[A-Z][a-z]+))\b",
    re.I,
)
_CALENDAR = frozenset({"scheduled_site", "series_site", "games_host", "new_date", "draft_site"})
_PLACE = r"[A-Z][a-z]{2,24}\b"
_END = r"(?=[,.]|$| [a-z])"
_ACRONYM = r"[A-Z]{3,6}"
_SIDE = rf"{_CAP}(?: {_CAP}){{0,2}}"
_ROUND = r"(?:first|second|third|fourth|fifth)(?: and final)?"
_MATCH = r"(?:ODI|Test|T20I)"
_NOT_PLACE = re.compile(rf"(?:{_MONTH}|[A-Z][a-z]+day)")


def _location(place):
    if place.upper() in CITIES:
        return "City"
    if place.upper() in STATES:
        return "State"
    if place.upper() in COUNTRIES:
        return "Country"
    return "Venue"


_SIGNING = re.compile(
    rf"\b(?P<first>{_PLACE}) and (?:{_CAP} ){{1,6}}(?P<second>{_PLACE}) signed "
    rf"(?P<document>an? (?:note|statement|agreement|memorandum|declaration)) in (?P<place>{_PLACE}) "
    r"(?:declaring|marking) the (?:substantial )?(?:conclusion|end) of "
    r"(?P<subject>[a-z-]+ (?:talks|negotiations))\b"
)
_TALKS = re.compile(
    rf"^(?P<a>{_PLACE}) and (?P<b>{_PLACE}) signed a joint statement on (?P<date>{_DATE})"
    rf"(?:,? \d{{4}})? (?:ending|to mark the end of) (?P<subject>{_ACRONYM}) negotiations\b"
)
_MEETING = re.compile(
    rf"^(?P<body>{_ACRONYM}) officials met (?P<guests>{_ACRONYM} (?:team |club )?"
    rf"(?:owners|captains|coaches|officials|representatives))"
    rf"(?: and (?:state|regional) associations?(?: officials)?)? in (?P<place>{_PLACE}){_END}"
)
_DECLARATION = re.compile(
    rf"^The (?P<city>{_PLACE}) (?P<group>[A-Z][A-Z0-9]{{1,6}}) summit produced "
    rf"(?:a final document called )?the (?P<name>{_PROPER} Declaration){_END}"
)
_HANDOVER = re.compile(
    rf"^(?P<old>{_PLACE}) (?:formally )?handed the (?P<group>{_ACRONYM}) chair(?:ship)? to "
    rf"(?P<new>{_PLACE})(?: on [A-Z][a-z]+day, {_DATE} \d{{4}},)? at the end of "
    rf"a (?:{_NUMBER}-day )?(?P<city>{_PLACE}) meeting\b"
)
_WORKS = re.compile(
    rf"^(?:{_CAP} ){{0,2}}Minister (?P<speaker>{_NAME}) asked officials to "
    rf"(?:speed up|expedite) the (?P<name>{_PLACE}) (?P<type>(?:{_CAP} ){{1,2}}(?:Scheme|Project)){_END}"
)
_CAMPUS = re.compile(
    rf"^The University of (?P<state>{_PLACE}) (?P<branch>{_PLACE}) received a letter of intent "
    rf"from {_CAP}['’]s {_PROPER} for a (?P<city>{_PLACE}) campus{_END}"
)


def _meetings(text):
    if (meeting := _MEETING.search(text)) and not _NOT_PLACE.fullmatch(meeting["place"]):
        place, guests, body = meeting["place"], meeting["guests"], meeting["body"]
        yield body, f"Body whose officials met {guests} in {place}, in initials", "delegation", 0.89
        yield place, f"Where {body} officials met {guests}", "delegation_place", 0.90


def _public(text):
    if note := _SIGNING.search(text):
        people = f"{note['first']} and {note['second']}"
        clue = f"Where {people} signed {note['document']} on {note['subject']}"
        yield note["place"], clue, "signing_place", 0.92
    if talks := _TALKS.search(text):
        countries = COUNTRIES | {"INDIA"}
        if {talks["a"].upper(), talks["b"].upper()} <= countries:
            for a, b in (("a", "b"), ("b", "a")):
                clue = f"{talks[a]}'s partner in the {talks['date']} statement ending {talks['subject']} talks"
                yield talks[b], clue, "negotiations", 0.89
    if summit := _DECLARATION.search(text):
        clue = f"Site of the {summit['group']} summit that produced the {summit['name']}"
        yield summit["city"], clue, "summit_site", 0.91
    if (transfer := _HANDOVER.search(text)) and transfer["city"].upper() in CITIES:
        clue = f"City of the {transfer['group']} handover from {transfer['old']} to {transfer['new']}"
        yield transfer["city"], clue, "handover_site", 0.90
    if works := _WORKS.search(text):
        label = works["type"].lower().capitalize()
        yield works["name"], f"{label} {works['speaker']} wants expedited", "public_works", 0.87
    if (campus := _CAMPUS.search(text)) and campus["city"].upper() in CITIES:
        clue = f"University of {campus['state']} campus named in plans for {campus['city']}"
        yield campus["branch"], clue, "campus_plan", 0.85


_CLUBS = re.compile(
    rf"^(?:The )?(?P<count>(?i:{_NUMBER})) (?P<league>{_PROPER}) (?:teams|franchises|clubs) "
    rf"are in (?P<place>{_PLACE}) for the (?P<year>\d{{4}}) (?P<event>(?:mini[ -])?auction|draft){_END}"
)
_AUCTION = re.compile(
    rf"^(?:The )?(?:{_PROPER} \((?P<abbr>{_ACRONYM})\)|(?P<league>{_ACRONYM})) "
    rf"(?P<year>\d{{4}}) (?P<event>(?:mini[ -])?auction|draft) was held in (?P<place>{_PLACE}){_END}"
)
_SHORTLIST = re.compile(
    rf"\badded (?P<players>{_NUMBER} {_CAP} (?:cricketers|players|bowlers|batters)) to the "
    rf"(?:{_PROPER} \((?P<abbr>{_ACRONYM})\)|(?P<league>{_ACRONYM})) "
    r"(?P<year>\d{4}) auction shortlist\b"
)
_SERIES = re.compile(
    rf"^(?P<a>{_SIDE}) lead (?P<b>{_SIDE}) \d+-\d+ in the {_NUMBER}-match (?P<match>{_MATCH}) "
    rf"series and play the (?P<round>{_ROUND}) game in (?P<place>{_PLACE}){_END}"
)
_DECIDER = re.compile(
    rf"^(?P<a>{_SIDE}) and (?P<b>{_SIDE}) are level at \d+-\d+ before the "
    rf"(?P<round>{_ROUND}) (?P<match>{_MATCH}) in (?P<place>{_PLACE}){_END}"
)
_RAIN = re.compile(
    rf"^Rain (?:ended|halted|stopped) the (?P<round>{_ROUND}) (?P<match>{_MATCH}) "
    rf"in (?P<place>{_PLACE}) with (?P<a>{_SIDE}) at \d+ for \d+ and (?P<b>{_SIDE}) \d+ for \d+\b"
)
_HOME = re.compile(rf"^(?P<ground>{_PLACE}) is (?P<team>{_ACRONYM})['’]s home ground{_END}")
_CHILDHOOD = re.compile(
    rf"^(?P<player>{_NAME}) grew up (?P<near>in|near|around) "
    rf"(?P<town>{_PROPER}), (?P<region>{_PLACE})(?=[,.]|$)"
)
_ALIAS = re.compile(
    rf"\bat (?P<ground>{_PLACE}), the (?P<venue>{_PROPER} (?:Stadium|Arena)) in (?P<city>{_PLACE}){_END}"
)
_HOST = re.compile(
    rf"^The (?P<event>{_PROPER} (?:Games|Championships|Cup|Trophy|Open)(?: \d{{4}})?) "
    rf"(?P<time>will be|(?:is|are) being|was|were) held (?:at (?P<site>{_PROPER}) )?"
    rf"in (?P<place>{_PLACE}){_END}"
)
_COMPETITION = re.compile(
    rf"^The (?P<sport>[a-z]+) competitions? (?:of|at) the (?:\d+(?:st|nd|rd|th) )?"
    rf"(?P<event>{_PROPER} Games)(?: \d{{4}})? (?:began|ended|reached (?:their|its) {_ROUND} day) "
    rf"at (?P<site>{_PROPER} (?:Stadium|Arena)) in (?P<place>{_PLACE}){_END}"
)
_CARD = re.compile(
    rf"^The (?:next )?(?P<organiser>{_ACRONYM}) (?P<event>card|tournament|final) "
    rf"is scheduled for (?P<place>{_PLACE}) on (?P<date>{_DATE}(?:,? \d{{4}})?)"
)
_RACE = re.compile(
    rf"\b(?:filly|colt|gelding|mare) (?P<winner>{_PLACE}), ridden by [A-Z][A-Za-z. ]{{1,35}}, "
    rf"won the (?P<race>{_PROPER} (?:Oaks|Derby|Stakes|Cup))(?: \(Gr\. \d\))? "
    rf"in (?P<place>{_PLACE})(?: on (?:[A-Z][a-z]+day, )?{_DATE},? (?P<year>\d{{4}}))?{_END}"
)


def _sport(text):
    if grew := _CHILDHOOD.search(text):
        clue = f"Where {grew['player']} grew up {grew['near']} {grew['town']}"
        yield grew["region"], clue, "childhood", 0.87
    if clubs := _CLUBS.search(text):
        group = f"{clubs['count'].lower()} {clubs['league']} teams"
        yield (
            clubs["place"],
            f"Where {group} gathered for the {clubs['year']} {clubs['event']}",
            "draft_site",
            0.90,
        )
    if auction := _AUCTION.search(text):
        league = auction["abbr"] or auction["league"]
        place = auction["place"]
        clue = f"{_location(place)} where the {auction['year']} {league} {auction['event']} took place"
        yield place, clue, "draft_site", 0.91
    if added := _SHORTLIST.search(text):
        league = added["abbr"] or added["league"]
        clue = f"{league} {added['year']} bidding event whose shortlist gained {added['players']}"
        yield "auction", clue, "shortlist", 0.87
    for pattern in (_SERIES, _DECIDER, _RAIN):
        if match := pattern.search(text):
            event = f"{match['round']} {match['match']} between {match['a']} and {match['b']}"
            venue = "Rain-hit venue" if pattern is _RAIN else "Venue"
            yield match["place"], f"{venue} for the {event}", "series_site", 0.92
    if home := _HOME.search(text):
        yield home["ground"], f"Home ground of {home['team']}", "home_ground", 0.84
        yield (
            home["team"],
            f"Team with {home['ground']} as its home ground, in initials",
            "home_team",
            0.85,
        )
    if alias := _ALIAS.search(text):
        clue = f"Another name for {alias['city']}'s {alias['venue']}"
        yield alias["ground"], clue, "venue_alias", 0.92
    if host := _HOST.search(text):
        label = _location(host["place"])
        time = host["time"]
        verb = "hosting" if "being" in time else "that hosted"
        if time == "will be":
            verb = "set to host"
        site = f" at {host['site']}" if host["site"] else ""
        yield host["place"], f"{label} {verb} the {host['event']}{site}", "games_host", 0.92
    if games := _COMPETITION.search(text):
        clue = f"Site of {games['event']} {games['sport']} at {games['site']}"
        yield games["place"], clue, "games_site", 0.90
    if card := _CARD.search(text):
        clue = f"Scheduled venue for the {card['organiser']} {card['event']} on {card['date']}"
        yield card["place"], clue, "scheduled_site", 0.90
    if (race := _RACE.search(text)) and race["place"].upper() in CITIES:
        year = f"{race['year']} " if race["year"] else ""
        yield (
            race["winner"],
            f"Winner of the {year}{race['race']} in {race['place']}",
            "race_winner",
            0.90,
        )
        yield race["place"], f"City where {race['winner']} won the {race['race']}", "race_site", 0.90


_AWARDS = re.compile(
    rf"^The (?P<short>{_ACRONYM}) Awards are organi[sz]ed by the (?P<body>{_PROPER}){_END}"
)


def _arts(text):
    if (show := _RESCHEDULE.search(text)) and show["city"].upper() in CITIES:
        clue = f"City where {show['artist']}'s {show['event']} moved from {show['before']} to {show['after']}"
        yield show["city"], clue, "new_date", 0.91
    if (awards := _AWARDS.search(text)) and awards["short"] == "".join(
        s[0] for s in awards["body"].split()
    ):
        yield "awards", f"Honours from the {awards['body']}", "event_prizes", 0.85


@lru_cache(maxsize=8)
def _extract(title, body, topic):
    rows = []
    grammar = {"sports": _sport, "current_affairs": _public, "entertainment": _arts}[topic]
    changed = _SCHEDULE_CHANGE.search(title) or _SCHEDULE_CHANGE.search(body)
    for text in dict.fromkeys((title, *_BREAK.split(body))):
        if not text or any(test.search(text) for test in (_DOUBT, _UNCERTAIN, RISK, SENSITIVE)):
            continue
        for generate in (_meetings, grammar):
            for word, clue, rule, quality in generate(text):
                if changed and rule in _CALENDAR:
                    continue
                if _NOT_PLACE.fullmatch(word) or word.upper() in BORING:
                    continue
                if not 4 <= len(clue.split()) <= 14 or len(clue) >= 100:
                    continue
                if word.upper() not in re.sub("[^A-Z]", "", clue.upper()):
                    rows.append((word.upper(), clue, rule, text, quality))
    return tuple(rows)


def propose(article: dict, entry: dict) -> list[dict]:
    """Return one entry's distinct definitions, strongest first."""
    if article["topic"] not in CORE:
        return []
    rows = _extract(article["title"], article["body"], article["topic"])
    choices = {}
    for word, clue, rule, evidence, quality in rows:
        if word != entry["answer"] or any(w != word and c == clue for w, c, *_ in rows):
            continue
        if entry["kind"] == "abbreviation" and "initials" not in clue:
            continue
        if rule not in choices or (quality, -len(clue)) > (
            choices[rule]["quality"],
            -len(choices[rule]["clue"]),
        ):
            choices[rule] = {"clue": clue, "rule": rule, "evidence": evidence, "quality": quality}
    return sorted(choices.values(), key=lambda d: (-d["quality"], d["clue"]))
