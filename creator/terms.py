"""Find headline entries with supporting mentions in a same-day report.

This stage can see published text, never a play or a player score. A word must
be visible to all three readers before it can enter a layout.
"""

from __future__ import annotations

import re
from collections import Counter, defaultdict

from news.topics import CORE, SENSITIVE
from solver.reader import candidate_spans

# The printed puzzle needs pronounceable, identifiable answers. Whitelisting
# concrete nouns supplements names without inviting arbitrary headline verbs.
NOUNS = frozenset(
    """
airport airline airlines flight flights railway train metro bridge tunnel highway port
vessel ship fleet battery solar energy power gold silver copper wheat sugar coffee tea
rice pepper cotton fruit mango apple onion dairy milk silk cocoa paper leather oil coal
vehicle car cars bike bikes scooter motor truck bus plane jet aircraft drone rocket
satellite rover planet moon earth mars orbit comet star asteroid robot robots space
screen phone phones laptop laptops tablet tablets camera cameras watch wallet card game
games console chip chips pixel browser app apps network software cable cloud data
bank banks shares stocks market bond bonds auction budget tax tariff rupee dollar yen
euro loan loans cash cheque rate profit revenue inflation retail shop stores jobs
vote voters polls senate court judge mayor minister cabinet bill law election council
chess hockey tennis rugby football soccer cricket golf boxing baseball racing squash
bat ball bowler batter wicket batters innings catch century runs pitch captain team
coach squad league trophy medal cup stadium arena final race jersey ticket tickets
film actor actors actress cinema movie films movies director trailer singer artist band
album concert music song songs show drama comedy series season sequel premiere
violin piano guitar dance festival theatre gallery museum book books author prize award
awards school college campus temple palace beach river lake hill island desert ocean
tiger lion bear leopard whale eagle panda elephant birds flower trees forest garden
""".upper().split()
)
BORING = frozenset(
    """
INDIA INDIAN INDIANS HINDUSTAN NEWS LATEST DAILY TIMES REPORT REPORTS PROFIT
BUSINESS STANDARD EXPRESS PRESS NDTV REUTERS SOURCE SOURCES BREAKING UPDATE UPDATES
LIVE WATCH PHOTOS VIDEO PICTURE POST POLICE STATE STATES CITY ASIAN NATIONAL SOUTH
NORTH EAST WEST EASTERN WESTERN SOUTHERN NORTHERN NEW OLD BIG SMALL FIRST LAST NEXT
NEWEST MORE LESS BIGGEST DAY TODAY RUN WEEK MONTH DAYS MONTHS WEEKS YEAR YEARS TIME
NOW TONIGHT EARLY LATE END PART TOP TAKE MAKE MAKES GET GETS LOOK SET SETS SEE LOOKS
HAS HAVE SAYS SAID SEEKS SHOWS OVER BACK GOES WORLD GLOBAL OPEN FULL LOW HIGH RISE FALL
LAUNCH NEW AGAIN TEAM MEN WOMEN MAN WOMAN GIRL BOY KIDS AGE ONE TWO THREE FOUR FIVE SIX
SEVEN EIGHT NINE TEN SECOND THIRD FIRST SIXTH THIRD FIFTH FOURTH THIRD HALF PLAN PLANS
BEST GOOD GOODBYE BAD WHY HOW WHO WHAT WHEN WHERE AMID ALSO PLUS FROM AFTER BEFORE
ALONG HERE OTHERS REAL KEY LARGE TOTAL ALL LONG GREAT NEW SHORT HEAD BIG MAJOR LEAD
START FREE STARTS GROUP PRIVATE LIMITED LTD INC GOVT UNION MINISTRY OFFICIAL MINISTER
CENTRE PMO CEO CFO COURT GOV INTERNATIONAL GENERAL CHIEF PRESIDENT PRIME PUBLIC BOARD
UNIVERSAL HOUSE MILLION BILLION CRORE LAKH PER CENT DOWN DAILY THIS HOUR IST IPL ODI
MONDAY TUESDAY WEDNESDAY THURSDAY FRIDAY SATURDAY SUNDAY JANUARY FEBRUARY MARCH APRIL
JUNE JULY AUGUST SEPTEMBER OCTOBER NOVEMBER DECEMBER JAN FEB MAR APR JUN JUL AUG SEP
SEPT OCT NOV DEC USA ASIA MID LOCAL UNIVERSITY HIGHER RESULTS SCHOOL SEVEN LIST
TEEN YOUTH CHILD TOLL KIDS GIRL BOY SON DAUGHTER HUSBAND WIFE SISTER BROTHER FATHER
MOTHER SON BABY WAR BORDER MILITARY ARMY ARMS CRIME CRISIS CONFLICT FIRE COURT VIRUS
LEAK CLAIMS CLASHES CLASH CASE CLIP FIGHT ROW TROUBLE THREAT BOMB GUN HIT FEAR FORMER
""".split()
)
RISK = re.compile(
    r"\b(?:rumours?|rumors?|unconfirmed|leaked?|speculat\w*|alleges?|allegedly|reportedly|"
    r"\d{1,2}-year-old|child(?:ren)?|minor|students?|schoolgirl|schoolboy|u-?1[1-8]|"
    r"terror|war|troops|conflict|shootout|riot|disaster|cyclone|earthquake|landslide|"
    r"accident|crash|abusive|racis\w*|illegal|hate|threat\w*|complaint\w*|rescue|"
    r"gunman|boycott|scandal\w*|evacuat\w*|injur\w*|illness|patients?|virus|risks?|"
    r"protest\w*|lawsuit|probe|row|jail|tragedy|missing|cancer|court|custody|"
    r"divorc\w*|harass\w*|guilty|dating|condemn\w*|victim\w*)\b",
    re.IGNORECASE,
)
_WORDS = re.compile(r"[A-Za-z]+")

# These narrower checks run on the entire report. The broader opening screen
# also catches words used in unrelated contexts such as "dead storage".
_VIOLENCE = re.compile(
    r"\b(?:air[ -]?strikes?|shelling|gunfire|gunshots?|shootings|stabbings?|massacre[ds]?|"
    r"bombings?|bombed|murdered|stabbed|shot dead|killed|assaulted|"
    r"hostages?|kidnapped|raped|(?:school|mass|fatal|deadly) shooting|lynch(?:ed|ing)|"
    r"armed (?:attacks?|clashes?)|sexual (?:assault|abuse|harassment|misconduct))\b",
    re.I,
)
_WEAPON = r"\b(?:drones?|missiles?|military|artillery|rockets?|terrorists?)\b"
_ATTACK = r"\b(?:strikes?|struck|attacks?|attacked)\b"
_STRIKE = re.compile(rf"{_WEAPON}[^.!?\n]{{0,80}}{_ATTACK}|{_ATTACK}[^.!?\n]{{0,80}}{_WEAPON}", re.I)
_ALLEGATION = re.compile(
    r"\b(?:alleg(?:e[ds]?|edly|ations?)|accus(?:e[ds]?|ations?)|indict(?:ed|ments?)|"
    r"charged with|suspected of|arrest(?:ed|s)?|prosecution)\b",
    re.I,
)
_MISCONDUCT = re.compile(
    r"\b(?:illegal(?:ly)?|fraud\w*|theft|bribery|bribes?|embezzlement|extortion|money laundering|"
    r"abuse|harassment|rape|trafficking|assault|kidnapping|murder|fertility|patients?|clinics?)\b",
    re.I,
)


def allowable(article: dict) -> bool:
    """Use the broader reading edition as distractors. Apply extra care to bylines used for play."""
    if article["topic"] not in CORE or article["title"].endswith("?"):
        return False
    lead = article["title"] + " " + article["body"][:380]
    if RISK.search(lead) or SENSITIVE.search(lead):
        return False
    text = article["title"] + "\n" + article["body"]
    if _VIOLENCE.search(text) or _STRIKE.search(text):
        return False
    # Don't link an allegation to an unrelated offence in another sentence.
    if _ALLEGATION.search(text):
        for sentence in re.split(r"(?<!\b[A-Z]\.)(?<!\bDr\.)(?<=[.!?]) +|\n+", text):
            if _ALLEGATION.search(sentence) and _MISCONDUCT.search(sentence):
                return False
    return True


def options(article: dict, frequency: Counter) -> list[dict]:
    if not allowable(article):
        return []
    title, body = article["title"], article["body"]
    mentions = defaultdict(list)
    seen = set()
    for spelling, start, end in candidate_spans(body):
        mentions[spelling].append((start, end))
    result = []
    for word, start, end in candidate_spans(title):
        if word in seen or word in BORING or not mentions[word] or len(set(word)) < 2:
            continue
        seen.add(word)
        surface = title[start:end]
        match, finish = mentions[word][0]
        evidence = body[match:finish]
        printed = surface if surface == evidence else evidence
        count = len(mentions[word])
        acronym = printed.isupper() and surface.isupper()
        named = printed[0].isupper() and surface[0].isupper() and not acronym
        if not named and not acronym and word not in NOUNS:
            continue
        # A headline in title case is not evidence of a proper noun.
        if named and word not in NOUNS:
            forms = [body[i:j] for i, j in mentions[word]]
            if sum(w[0].isupper() for w in forms) < count * 0.8 or (
                start == 0
                and not any(i and body[i - 2 : i] not in (". ", "\n\n") for i, _ in mentions[word])
            ):
                continue
        if acronym and (len(word) > 5 or count < 2):
            continue
        if count < 2 and (not named or match > 650):
            continue
        if not re.search("[AEIOUY]", word) and not acronym:
            continue
        if re.search(r"\d", title[max(0, start - 1) : start] + title[end : end + 1]):
            continue
        # Quality is for editor tie breaks. No solver weights or trial attempts.
        quality = (
            0.26
            + 0.14 * min(1.0, count / 4)
            + 0.15 * (match < 300)
            + 0.13 * (named and word not in NOUNS)
            + 0.10 * (word in NOUNS)
            + 0.10 * (4 <= len(word) <= 8)
            + 0.07 * (frequency[word] <= 3)
            + 0.06 * (len(article["citations"]) >= 2)
            + 0.06 * (frequency[word] == 1)
        )
        result.append(
            {
                "answer": word,
                "surface": printed,
                "article_id": article["id"],
                "topic": article["topic"],
                "event_id": article["id"],
                "quality": min(1.0, round(quality, 3)),
                "kind": "abbreviation" if acronym else "name" if named and word not in NOUNS else "noun",
                "mentions": count,
                "titles": frequency[word],
                "span": {"title": [start, end], "body": [match, finish]},
            }
        )
    return sorted(result, key=lambda a: (-a["quality"], -min(a["mentions"], 6), a["span"]["title"][0]))


def shortlist(pack: dict, per_topic: int = 48, per_story: int = 2) -> tuple[list[dict], dict]:
    """Round-robin topic order, then take the strongest still unused terms per report."""
    frequency = Counter(
        word for a in pack["articles"] for word in {w for w, _, _ in candidate_spans(a["title"])}
    )
    groups = defaultdict(list)
    for article in pack["articles"]:
        entries = options(article, frequency)
        if entries:
            groups[article["topic"]].append(entries)

    def priority(entries):
        score = sum(e["quality"] / (1 + i * 2) for i, e in enumerate(entries[:per_story]))
        return -round(score, 5), entries[0]["article_id"]

    orders = {key: iter(sorted(groups[key], key=priority)) for key in CORE}
    selected, used = [], set()
    for _ in range(per_topic):
        for key in CORE:
            for group in orders[key]:
                keep = [w for w in group if w["answer"] not in used][:per_story]
                if keep:
                    selected.extend(keep)
                    used.update(w["answer"] for w in keep)
                    break
    return selected, {
        "articles": len(pack["articles"]),
        "eligible_stories": {key: len(groups[key]) for key in CORE},
        "eligible_terms": sum(len(g) for gs in groups.values() for g in gs),
        "shortlisted_stories": len({w["article_id"] for w in selected}),
        "shortlisted": len(selected),
        "per_topic": per_topic,
        "per_story": per_story,
    }
