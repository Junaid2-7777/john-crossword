"""Current-affairs clues from explicit product, market and public event details.

Bind a number to its unit and subject in one sentence. Avoid guessing an
antecedent for "it", translating currencies, or turning a proposal into a sale.
"""

from __future__ import annotations

import re
from functools import lru_cache

from news.topics import SENSITIVE

from .categories import BUSINESSES, CITIES, COUNTRIES, STATES
from .patterns import _BREAK, _CAP, _DATE, _DOUBT, _NUMBER, _PROPER
from .terms import RISK

_SKIP = re.compile(
    r"\b(?:tipster|leaks?|leaked|tipped|estimat\w+|forecast\w*|disputed|unofficial|rejected|"
    r"cancelled|delayed|postponed|contradict\w*|hoax|untrue|breach|attack\w*|controvers\w*|"
    r"alleg\w*|criticis\w*|smuggl\w*|expected|accuse\w*)\b",
    re.I,
)
_VALUE = r"\d[\d,]*(?:\.\d+)?"
_CASH = rf"(?:[$₹]|Rs\.? ){_VALUE}(?: (?:lakh|crore|million|billion))?"
_PART = r"(?:[A-Z][A-Za-z0-9]*|[a-z][A-Z][A-Za-z0-9]*|\d+[A-Za-z0-9]*)(?:[.-][A-Za-z0-9]+)*"
_MODEL = rf"{_PART}(?: {_PART}){{0,3}}"
_END = r"(?=[,.]|$| [a-z])"
_BRAND = rf"(?P<brand>{_CAP})"
_COUNTRIES = COUNTRIES | {"INDIA"}

# Launch, price and component figures describe different relationships.
_PRICE = re.compile(
    rf"^(?:The |In India, the )?{_BRAND} (?P<model>{_MODEL}) "
    rf"(?P<verb>starts at|costs|is priced from) (?P<price>{_CASH}){_END}"
)
_DEBUT = re.compile(
    rf"^{_BRAND} (?:has )?(?:launched|introduced|released|unveiled) (?:the |its )?(?P<model>{_MODEL}) "
    rf"(?:in (?P<market>{_CAP})|on (?P<date>{_DATE})){_END}"
)
_CHANNEL = re.compile(
    rf"^{_BRAND} (?:has )?(?:launched|introduced) (?:its )?(?P<service>{_PROPER})"
    rf"(?: and {_PROPER})? in (?P<country>{_CAP}) through (?P<partner>{_CAP}){_END}"
)
_APP = re.compile(
    rf"^{_BRAND} (?:has )?(?:launched|released) (?:its |the )?(?P=brand) (?P<name>{_CAP}) "
    rf"app for (?P<platform>{_PART}) users\b"
)
_SETTINGS = re.compile(
    rf"^On (?P<platform>{_PART}), the (?:latest )?(?P<app>{_CAP}) update (?:shows|adds|includes) "
    rf"a (?P<section>{_PROPER}) section under (?P<menu>{_CAP}) in Settings\b"
)
_VOICE = re.compile(
    rf"(?P<app>{_CAP})['’]s (?P<mode>[a-z]+) mode (?:now )?supports (?P<count>\d+) languages"
    r"(?:, up from \d+,)? and (?P<feature>[a-z]+) supports (?P<other>\d+)(?: languages)?[,.]"
)
_PLAN = re.compile(
    rf"^{_BRAND} (?:plans|aims|is set) to launch its (?P<model>{_CAP}) (?P<type>rocket|spacecraft) "
    r"on Flight (?P<number>\d+)\b"
)
_PROPOSED = re.compile(
    rf"^{_BRAND} (?:has )?proposed an? (?P<type>(?:[a-z-]+ ){{1,3}}"
    rf"(?:centre|center|platform|network|terminal|service|system|hub)) called (?P<name>{_CAP}){_END}"
)
_TV = re.compile(
    rf"^{_BRAND} smart TV owners in (?P<n>\d+) countries can (?:now )?(?:play|stream) "
    rf"(?P<title>{_MODEL}) through (?P<platform>{_PROPER}){_END}"
)
_DEVICE = re.compile(
    rf"(?:^|, while )(?:The |the )?(?P<model>{_MODEL}) (?:has|uses|features|adds|packs) "
    r"(?:a [a-z-]+ lens and )?(?:a |an )?(?:newer |brighter )?"
    rf"(?:(?P<hz>\d+Hz) (?:AMOLED |OLED )?screen|(?P<chip>{_MODEL}) chip|"
    rf"(?P<battery>{_VALUE}mAh) battery)\b"
)


def _products(text):
    if (
        (price := _PRICE.search(text))
        and price["brand"].upper() in BUSINESSES
        and re.search(r"\d", price["model"])
    ):
        verb = "costs" if price["verb"] == "costs" else "starts at"
        amount = price["price"].replace("Rs.", "Rs")
        yield price["brand"], f"Brand whose {price['model']} {verb} {amount}", "model_price", 0.89
    if (sale := _DEBUT.search(text)) and sale["brand"].upper() in BUSINESSES:
        brand, model, market = sale["brand"], sale["model"], sale["market"]
        if re.search(r"\d", model):
            if market and market.upper() in _COUNTRIES:
                yield market, f"Country where {brand} launched the {model}", "launch_market", 0.87
                feature = re.match(
                    rf", its first (?:phone|smartphone|tablet|laptop) with a ({_VALUE}mAh) battery\b",
                    text[sale.end() :],
                )
                if feature:
                    yield (
                        "battery",
                        f"{brand} {model} power pack rated at {feature[1]}",
                        "power_pack",
                        0.92,
                    )
            if date := sale["date"]:
                yield brand, f"Company behind the {date} release of {model}", "dated_launch", 0.89
                if len(model.split()) == 2 and model.split()[-1].isalpha():
                    code, name = model.split()
                    yield name, f"Name after {code} in {brand}'s {date} release", "model_name", 0.85
    if (via := _CHANNEL.search(text)) and via["brand"].upper() in BUSINESSES:
        brand, service, country, partner = via["brand"], via["service"], via["country"], via["partner"]
        yield (
            brand,
            f"Company that introduced {service} in {country} through {partner}",
            "distribution",
            0.89,
        )
        yield partner, f"{brand}'s channel for {service} in {country}", "distribution", 0.86
    if app := _APP.search(text):
        brand, name, platform = app["brand"], app["name"], app["platform"]
        yield "app", f"Short term for the {brand} {name} program on {platform}", "app_type", 0.83
        feature = re.search(r"\b([a-z]+ tracking)\b", text[app.end() :])
        if feature:
            yield name, f"Word after {brand} in its {platform} app for {feature[1]}", "app_name", 0.85
    if menu := _SETTINGS.search(text):
        detail = f"{menu['section']} under {menu['menu']} on {menu['platform']}"
        yield menu["app"], f"App with {detail}", "settings", 0.92
    if mode := _VOICE.search(text):
        detail = (
            f"{mode['count']} languages in {mode['mode']} mode and {mode['other']} for {mode['feature']}"
        )
        yield mode["app"], f"Service supporting {detail}", "language_count", 0.93
    if (plan := _PLAN.search(text)) and plan["brand"].upper() in BUSINESSES:
        brand, model, number = plan["brand"], plan["model"], plan["number"]
        yield (
            model,
            f"{plan['type'].capitalize()} {brand} plans to launch on Flight {number}",
            "mission",
            0.91,
        )
        yield brand, f"Company planning Flight {number} of its {model} {plan['type']}", "mission", 0.91
    if (proposal := _PROPOSED.search(text)) and proposal["brand"].upper() in BUSINESSES:
        brand, kind, name = proposal["brand"], proposal["type"], proposal["name"]
        yield name, f"{brand}'s proposed {kind}", "proposal", 0.89
        yield brand, f"Company proposing the {kind} called {name}", "proposal", 0.89
    if (tv := _TV.search(text)) and tv["brand"].upper() in BUSINESSES:
        platform, title = tv["platform"], tv["title"]
        if re.fullmatch(r"[A-Z]{2,6} \d+", title):
            clue = f"Smart TV brand offering {title} via {platform} in {tv['n']} countries"
            yield tv["brand"], clue, "tv_service", 0.89
            clue = f"Game initials before {title.split()[1]} on {tv['brand']} TVs via {platform}"
            yield title.split()[0], clue, "game_initials", 0.85
    for part in _DEVICE.finditer(text):
        model = part["model"]
        if not re.search(r"[a-zA-Z].*\d", model):
            continue
        if part["hz"]:
            yield "screen", f"{part['hz']} display on the {model}", "display", 0.91
        elif part["chip"]:
            yield "chip", f"{part['chip']} processor inside the {model}", "processor", 0.87
        else:
            yield "battery", f"{model} power pack rated at {part['battery']}", "power_pack", 0.90


_INVESTOR = re.compile(rf"^(?P<buyer>{_CAP}), an? (?P<value>{_CASH}) (?P<target>{_CAP}) investor,")
_OFFER = re.compile(
    rf"^(?P<company>{_PROPER})['’]s (?:(?P<value>{_CASH}) )?IPO "
    r"(?:closed|was) fully subscribed(?: on (?:the |its )?(?P<day>first|second|third|final) day)?\b"
)
_LISTING = re.compile(
    rf"^(?P<name>{_PROPER})(?P<shares> shares)? listed "
    rf"(?:on the (?P<exchange>[A-Z]{{3,5}})(?: on {_DATE})? at (?P<price>{_CASH})"
    rf"|at (?P<amount>{_CASH}) on the (?P<market>[A-Z]{{3,5}}))\b"
)
_CLOSE = re.compile(
    rf"(?:^|, while )(?:The |the )?(?:BSE )?(?P<name>Nifty|Sensex|Nasdaq)(?: 50)? "
    rf"(?:closed|ended)(?: [A-Z][a-z]+day, {_DATE})? at (?P<level>{_VALUE}), "
    rf"(?P<move>up|down) (?P<points>{_VALUE}) points\b"
)
_WEEK = re.compile(
    rf"^The (?P<index>Nifty|Sensex|Nasdaq) ended the week (?P<change>{_VALUE}) percent "
    rf"(?P<direction>lower, losing|higher, gaining) (?P<points>{_VALUE}) points\b"
)
_STAKE = re.compile(
    rf"^(?P<buyer>{_CAP}) (?:has )?(?:bought|acquired) a (?P<share>{_VALUE}%) stake in "
    rf"(?P<first>{_CAP}) (?P<last>{_CAP}) for (?P<price>{_CASH}){_END}"
)


def _markets(text):
    if stake := _INVESTOR.search(text):
        buyer, target, value = stake["buyer"], stake["target"], stake["value"]
        yield buyer, f"Investor with a {value} stake in {target}", "stake", 0.91
        yield target, f"Company with {buyer} as a {value} investor", "stake", 0.89
    if (offer := _OFFER.search(text)) and (offer["value"] or offer["day"]):
        company, value = offer["company"], offer["value"]
        detail = (
            f"{value} share offering"
            if value
            else f"share sale fully subscribed on its {offer['day']} day"
        )
        yield "IPO", f"{company}'s {detail}, in brief", "offering", 0.88
    if listing := _LISTING.search(text):
        market, price = listing["exchange"] or listing["market"], listing["price"] or listing["amount"]
        company = listing["name"]
        if " " not in company:
            yield company, f"Company whose {market} debut price was {price}", "listing", 0.90
        if listing["shares"]:
            yield (
                "shares",
                f"Equity units of {company} listed at {price} on the {market}",
                "equity",
                0.85,
            )
        yield market, f"Exchange where {company} listed at {price}, in initials", "exchange", 0.88
    for close in _CLOSE.finditer(text):
        clue = f"Index closing at {close['level']}, {close['move']} {close['points']} points"
        yield close["name"], clue, "index_close", 0.91
    if week := _WEEK.search(text):
        trend = "down" if week["direction"].startswith("lower") else "up"
        clue = f"Index ending the week {trend} {week['points']} points, or {week['change']} percent"
        yield week["index"], clue, "index_week", 0.91
    if deal := _STAKE.search(text):
        where = f"in {deal['buyer']}'s {deal['price']} stake purchase"
        yield deal["first"], f"Word before {deal['last']} {where}", "stake_target", 0.78
        yield deal["last"], f"Word after {deal['first']} {where}", "stake_target", 0.78


_BUDGET = re.compile(
    rf"^Finance Minister (?P<minister>{_PROPER}) (?:is set to|will) present the "
    rf"(?:Union )?Budget on (?P<date>{_DATE})"
)
_PLAN_APPROVED = re.compile(
    rf"^The (?P<state>{_CAP}) government (?:has )?approved a "
    rf"(?P<duration>{_NUMBER}-year),? (?P<cost>{_CASH}) plan to restore "
    rf"(?P<name>{_CAP}) (?P<type>Lake|River|Fort|Palace|Temple|Park)\b"
)
_POLICY = re.compile(
    rf"the (?P<place>{_CAP}) (?P<name>{_PROPER}) Policy(?: \d{{4}})? was notified on (?P<date>{_DATE})"
)
_TRANSFER = re.compile(
    rf"^(?P<old>{_CAP}) (?:formally )?(?:handed|gave|passed) the (?P<group>[A-Z]{{3,8}}) "
    rf"(?:chairship|presidency|chairmanship) to (?P<new>{_CAP}){_END}"
)
_SESSION = re.compile(
    rf"\b(?P<season>Winter|Monsoon) Session (?:that runs|runs|will run) "
    rf"from (?P<start>\d+) to (?P<end>{_DATE}) with (?P<count>{_NUMBER}) sittings\b"
)
_STATE_INTENT = re.compile(
    rf"^(?P<state>{_CAP}) (?P<plan>plans|considers|to study|to press for) "
    r"(?P<what>[A-Za-z0-9][A-Za-z0-9' -]{12,72})$"
)
_ANNIVERSARY = re.compile(
    rf"^(?P<place>{_CAP}) (?:celebrated|marked) its (?P<n>\d+(?:st|nd|rd|th)) (?P<event>{_PROPER} Day) "
    rf"on (?:[A-Z][a-z]+day, )?(?P<date>{_DATE})"
)
_COMMITTEE = re.compile(
    rf"^(?P<place>{_CAP}) (?:has )?formed a (?:committee|panel) led by "
    rf"(?P<head>(?:(?:[A-Z]\.){{1,3}} )?{_PROPER}) to draft a (?:new )?(?P<policy>[a-z-]+ policy)\b"
)
_BILL = re.compile(
    r"\b[Bb]ill (?:for the [A-Z][a-z]+ Session )?to raise the (?P<type>[a-z]+ investment) limit in "
    rf"public sector banks from (?P<old>{_VALUE}%) to (?P<new>{_VALUE}%)"
)
_MEETING = re.compile(
    rf"^(?P<state>{_CAP}) (?:has )?(?P<verb>exchanged|signed) (?P<n>\d+) memorandums of understanding "
    rf"at (?P<article>an?) (?P<city>{_CAP}) (?P<type>[a-z]+['’]? meeting)\b"
)
_LAUNCH = re.compile(
    rf"^(?P<place>{_CAP}) Chief Minister (?P<speaker>{_PROPER}) launched "
    rf"(?:(?P<product>an? [A-Z]{{2,4}} (?:[a-z]+ ){{0,2}}(?:kiosk|service|portal|app)) on {_DATE}"
    rf"|the (?P<policy>{_PROPER} Policy [\d.]+) and (?P<next>{_PROPER} Policy \d{{4}}))\b"
)


def _public(text):
    if budget := _BUDGET.search(text):
        clue = f"Fiscal plan {budget['minister']} is due to present on {budget['date']}"
        yield "budget", clue, "fiscal_plan", 0.89
    if (plan := _PLAN_APPROVED.search(text)) and plan["state"].upper() in STATES:
        state, name, kind = plan["state"], plan["name"], plan["type"]
        yield (
            state,
            f"State backing a {plan['duration']} plan to restore {name} {kind}",
            "restoration",
            0.92,
        )
        yield name, f"{kind} in {state}'s {plan['cost']} restoration plan", "restoration", 0.92
    if policy := _POLICY.search(text):
        place = policy["place"]
        kind = "City" if place.upper() in CITIES else "State" if place.upper() in STATES else ""
        if kind:
            clue = f"{kind} whose {policy['name']} Policy was notified on {policy['date']}"
            yield place, clue, "policy_notice", 0.90
    if transfer := _TRANSFER.search(text):
        old, new, group = transfer["old"], transfer["new"], transfer["group"]
        if old.upper() in _COUNTRIES and new.upper() in _COUNTRIES:
            yield new, f"Country taking over the {group} chair from {old}", "handover", 0.93
            yield group, f"Group whose chair passed from {old} to {new}, in initials", "handover", 0.90
    if (session := _SESSION.search(text)) and session["end"][0].isdigit():
        dates = f"{session['start']}–{session['end']}"
        clue = f"Season in the name of the {dates} session with {session['count']} sittings"
        yield session["season"], clue, "session", 0.86
    if (intent := _STATE_INTENT.fullmatch(text)) and intent["state"].upper() in STATES:
        plan, what = intent["plan"], intent["what"]
        if not re.search(r"\b(?:says?|amid|warns?|after|will|but|as|claims?)\b", what, re.I):
            if plan == "plans" and re.match(rf"^{_PROPER} campaign\b", what):
                label = "planning the"
            elif plan.startswith("to "):
                label = "set " + plan
                if plan == "to study" and what.startswith("plan for "):
                    what = "a " + what
            else:
                label = "that " + plan
            yield intent["state"], f"State {label} {what}", "state_plan", 0.84
    if (day := _ANNIVERSARY.search(text)) and day["place"].upper() in STATES:
        clue = f"State that marked its {day['n']} {day['event']} on {day['date']}"
        yield day["place"], clue, "anniversary", 0.88
    if (group := _COMMITTEE.search(text)) and group["place"].upper() in STATES:
        clue = f"State that picked {group['head']} to lead its {group['policy']} panel"
        yield group["place"], clue, "policy_panel", 0.90
    if bill := _BILL.search(text):
        detail = f"{bill['type']} cap from {bill['old']} to {bill['new']}"
        yield "bill", f"Proposed legislation raising public banks' {detail}", "draft_law", 0.91
        yield (
            "banks",
            f"Public-sector lenders facing a proposed {bill['new']} {bill['type']} cap",
            "lenders",
            0.88,
        )
    if meeting := _MEETING.search(text):
        state, city, n = meeting["state"], meeting["city"], meeting["n"]
        if state.upper() in STATES and city.upper() in CITIES:
            detail = f"{meeting['verb']} {n} MoUs"
            yield (
                state,
                f"State that {detail} at {meeting['article']} {city} {meeting['type']}",
                "agreements",
                0.88,
            )
            yield city, f"City where {state} {detail}", "agreements", 0.90
    if (event := _LAUNCH.search(text)) and event["place"].upper() in STATES:
        if event["product"]:
            clue = f"State where {event['speaker']} launched {event['product']}"
        else:
            clue = f"State that launched both {event['policy']} and {event['next']}"
        yield event["place"], clue, "public_launch", 0.90


_EVENT = rf"{_CAP}(?: (?:and |of )?{_CAP}){{0,5}}(?: \d{{4}})?"
_EVENT_WORD = re.compile(
    r"\b(?:summit|fair|exhibition|conference|forum|expo|fest|festival|show)\b", re.I
)
_HOST = re.compile(
    rf"^(?:(?P<state>{_CAP}) (?:will hold|will host|hosted) the (?P<event>{_EVENT})"
    rf"|(?:The )?(?P<show>{_EVENT}(?: festival| conference| summit)?) (?:will be held|was held|opened|began)) "
    rf"(?:at (?P<venue>{_PROPER})(?: in|,)|in) (?P<city>{_CAP}){_END}"
)
_ROUTE = re.compile(
    rf"^(?P<carrier>{_PROPER}) will (?:use|put) its (?P<plane>{_MODEL}) on "
    rf"(?P<origin>{_CAP}) to (?P<destination>{_CAP})(?: {_CAP})? flights from (?P<date>{_DATE})"
)
_TRAIN = re.compile(
    rf"^The (?:first |second |third )?(?P<a>{_CAP}) (?P<b>{_CAP}) Express "
    rf"between (?P<origin>{_PROPER}) and (?P<destination>{_PROPER}) was flagged off\b"
)
_TOWN = re.compile(
    rf"^Tourism to (?P<name>{_CAP}), a (?P<kind>(?:resort|coastal|port) (?:town|city)) "
    rf"on (?P<country>{_CAP})['’]s (?P<coast>{_CAP}) coast, (?:has|have) (?:fallen|declined|dropped)\b"
)
_RESCHEDULE = re.compile(
    rf"^(?P<artist>{_PROPER})['’]s (?P<city>{_CAP}) (?P<event>concert|show|performance) "
    rf"(?:has been|was) moved from (?P<before>{_DATE}) to (?:[A-Z][a-z]+day, )?(?P<after>{_DATE})"
)
_FLEET = re.compile(
    rf"^The fleet (?:has|includes) (?P<part>{_NUMBER} (?:electric |diesel )?"
    r"(?:buses|cars|trucks|vans|autorickshaws|vehicles|planes|aircraft)), "
    rf"(?P<more>{_NUMBER} (?:[a-z-]+ )?(?:loaders|cars|trucks|buses|vans|vehicles|planes|aircraft))\b"
)


def _places(text):
    if (host := _HOST.search(text)) and host["city"].upper() in CITIES:
        event, state, city = host["event"] or host["show"], host["state"], host["city"]
        article = "the " if _EVENT_WORD.search(event) else ""
        if len(event.split()) >= 2 and (article or "held at" in text):
            venue = f" at {host['venue']}" if host["venue"] else ""
            yield city, f"Host city for {article}{event}{venue}", "event_city", 0.90
            if state and state.upper() in STATES:
                yield state, f"State hosting the {event} in {city}", "event_state", 0.88
    if route := _ROUTE.search(text):
        carrier, plane = route["carrier"], route["plane"]
        origin, destination = route["origin"], route["destination"]
        if origin.upper() in CITIES and destination.upper() in CITIES:
            yield (
                origin,
                f"Departure city for {carrier}'s {plane} flights to {destination}",
                "route",
                0.92,
            )
            yield destination, f"Destination of {carrier}'s {plane} flights from {origin}", "route", 0.92
    if service := _TRAIN.search(text):
        route = f"on the express linking {service['origin']} and {service['destination']}"
        yield service["a"], f"Word before {service['b']} {route}", "express_name", 0.85
        yield service["b"], f"Word after {service['a']} {route}", "express_name", 0.85
    if town := _TOWN.search(text):
        clue = f"{town['kind'].capitalize()} on {town['country']}'s {town['coast']} coast with falling tourism"
        yield town["name"], clue, "resort", 0.87
    if (event := _RESCHEDULE.search(text)) and event["city"].upper() in CITIES:
        clue = f"City where {event['artist']}'s {event['event']} moved to {event['after']}"
        yield event["city"], clue, "new_date", 0.91
    if fleet := _FLEET.search(text):
        clue = f"Group of vehicles including {fleet['part']} and {fleet['more']}"
        yield "fleet", clue, "vehicles", 0.87


@lru_cache(maxsize=8)
def _extract(title, body):
    rows = []
    for text in dict.fromkeys((title, *_BREAK.split(body))):
        if (
            not text
            or _SKIP.search(text)
            or _DOUBT.search(text)
            or RISK.search(text)
            or SENSITIVE.search(text)
        ):
            continue
        for grammar in (_products, _markets, _public, _places):
            for word, clue, rule, quality in grammar(text):
                if rule == "state_plan" and text != title:
                    continue
                if not 4 <= len(clue.split()) <= 14 or len(clue) >= 100:
                    continue
                if word.upper() in re.sub("[^A-Z]", "", clue.upper()):
                    continue
                rows.append((word.upper(), clue, rule, text, quality))
    return tuple(rows)


def propose(article: dict, entry: dict) -> list[dict]:
    """Supply fact-based candidates for one eligible current-affairs entry."""
    if article["topic"] != "current_affairs":
        return []
    drafts = _extract(article["title"], article["body"])
    result = {}
    for word, clue, rule, evidence, quality in drafts:
        if word != entry["answer"] or any(other != word and hint == clue for other, hint, *_ in drafts):
            continue
        if entry["kind"] == "abbreviation" and "initials" not in clue and "in brief" not in clue:
            continue
        if clue not in result or quality > result[clue]["quality"]:
            result[clue] = {"clue": clue, "rule": rule, "evidence": evidence, "quality": quality}
    return sorted(result.values(), key=lambda row: (-row["quality"], row["clue"]))
