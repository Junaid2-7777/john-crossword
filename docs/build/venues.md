# Event and venue clues

[The venue writer](../../creator/venues.py) gives the editor short definitions
for events, places and participants. A clue must have a single supporting
headline or sentence. The [term filter](../../creator/terms.py) still requires
the answer in both headline and body. The writer only sees the article and the
eligible entry. It uses the [shared sentence and date patterns](patterns.md)
and the [concert rescheduling pattern](brieffacts.md).

## What the wording preserves

- A signed statement ending negotiations supplies a partner or a signing place.
  It does not establish that a trade agreement took effect.
- Teams gathering for an auction and a completed auction use different verbs.
  A series venue carries the match format, stage and both sides. A race winner
  gets the year when the sentence supplies it in a recognised date format.
- A planned host is “set to host”. An ongoing host is “hosting”. A scheduled
  card keeps its date. Cancellation or relocation language elsewhere in the
  report can disqualify scheduling clues. A concert date change keeps both dates.
- The writer drops a clue if it offers identical wording for different answers
  in the same article. Each rule supplies at most one draft per entry. A
  stadium alias and a home team can provide independent definitions.

## Examples kept by the editor

These clues adapt AllIndia.news articles under
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). They come from
generated drafts, with each answer linked to its source.

| December 2026 | Clue | Answer |
| --- | --- | --- |
| 16 | Where Goyal and Greer signed a note on trade talks | [MIAMI](https://allindia.news/news/india-us-declare-substantial-conclusion-of-trade-talks-in-miami/) |
| 16 | Where ten IPL teams gathered for the 2027 mini-auction | [GOA](https://allindia.news/news/ipl-2027-auction-in-goa-what-each-team-needs/) |
| 16 | Another name for Chennai's MA Chidambaram Stadium | [CHEPAUK](https://allindia.news/news/brevis-shares-chepauk-photo-csk-fans-read-loyalty-signal/) |
| 16 | Body whose officials met IPL team owners in Goa, in initials | [BCCI](https://allindia.news/news/bcci-proposes-home-and-away-jerseys-and-2008-retro-kits-for-ipl/) |
| 18 | Rain-hit venue for the second ODI between Australia and Sri Lanka | [DAMBULLA](https://allindia.news/news/rain-washes-out-australias-second-odi-in-dambulla-despite-litchfield-and-voll/) |
| 19 | City where Arijit Singh's concert moved from 9 January to 24 January | [AHMEDABAD](https://allindia.news/news/arijit-singh-ahmedabad-show-moved-to-24-january-2027/) |
| 19 | Scheduled venue for the UFC card on 16 January 2027 | [DALLAS](https://allindia.news/news/no-ufc-event-on-20-december-2026-next-card-set-for-dallas/) |
| 20 | City set to host the Senior National Wrestling Championships at Banaras Hindu University | [VARANASI](https://allindia.news/news/top-wrestlers-set-for-national-wrestling-championships-in-varanasi/) |

## Development checks on 1 January 2027

Only the 16 December sample has a cutoff. It includes 32 stories with the last
available revision strictly before 04:45 IST. The other three samples use their
complete cached editions. “Stories” counts sources that yielded venue drafts.
“Kept” counts exact article, answer, rule and clue matches in the compiled bank.

| Sample | Articles | Stories | Answers | Drafts | Kept | Draft digest prefix |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| 16 Dec before 04:45 | 32 | 9 | 10 | 11 | 10 | a6ee91e5199977a8 |
| 18 Dec | 323 | 4 | 4 | 4 | 4 | 99d82b18c6c8a063 |
| 19 Dec | 308 | 5 | 6 | 6 | 6 | dd1472644f37eeb6 |
| 20 Dec | 221 | 3 | 3 | 3 | 3 | 3e4a7162ff854063 |

All 24 drafts passed the individual bank checks. The bank kept the stadium
alias for CHEPAUK ahead of “Home ground of CSK”. The other 22 drafts survived.

On 16 December, holding all other writers and construction settings fixed
gave the following comparison.

| Venue writer | Answers | Events | Events with definitions | Legal grids | Combinations |
| --- | ---: | ---: | ---: | ---: | ---: |
| Disabled | 14 | 10 | 7 | 84 | 93 |
| Enabled | 23 | 15 | 13 | 184 | 342 |

Both pools covered the three core topics under the usual two-gap cap. The
additional definitions remove the event count's lower bound of one forced gap.
Crossings and other constraints can still require a gap. The comparison
measures construction only. No puzzles were selected or played.

## Reproduction

Python 3.11.17 and 3.14.7 returned identical counts and ordered draft digests.
Run `python -m unittest tests.test_venues` for the 14 synthetic tests. The
following check uses local editions and cached sentence analyses in memory.

```python
from collections import Counter
from datetime import datetime
from unittest.mock import patch
from creator import bank, syntax, terms, venues
from news import edition
from news.acquire import IST
from solver.reader import candidate_spans
from tools.prefix_study import _available_at, _measure, _project

for day in ("2026-12-16", "2026-12-18", "2026-12-19", "2026-12-20"):
    pack = edition.load(day)
    parsed = syntax.load(pack)
    if day == "2026-12-16":
        cutoff = datetime.fromisoformat(day + "T04:45:00").replace(tzinfo=IST)
        rows = [a for a in pack["articles"] if _available_at(a, day) < cutoff]
        with patch.object(venues, "propose", return_value=[]):
            print("Disabled", _measure(*_project(pack, parsed, rows)))
        pack, compiled = _project(pack, parsed, rows)
        print("Enabled", _measure(pack, compiled))
    else:
        compiled = bank.compile_bank(pack, parsed)
        bank.verify(pack, compiled)
    articles = pack["articles"]
    freq = Counter(w for a in articles for w in {s[0] for s in candidate_spans(a["title"])})
    drafts = []
    for a in articles:
        if bank._GOSSIP.search(a["title"]):
            continue
        for e in terms.options(a, freq):
            for d in venues.propose(a, e):
                bank._variant(a, e, d)
                drafts.append((a["id"], e["answer"], d))
    kept = {
        (e["article_id"], e["answer"], v["rule"], v["clue"])
        for e in compiled["candidates"]
        for v in e["variants"]
    }
    retained = kept & {(aid, w, d["rule"], d["clue"]) for aid, w, d in drafts}
    print(
        day,
        len(articles),
        len({a for a, _, _ in drafts}),
        len({w for _, w, _ in drafts}),
        len(drafts),
        len(retained),
        edition.digest(drafts)[:16],
    )
```

## Limits

The grammar misses unfamiliar constructions and multiword location answers.
It can suppress valid fixtures when an unrelated event is cancelled in the same
article. It cannot detect every correction or establish which place a person
will recall for a recurring tournament. The early sample contains a single
entertainment story, so two answer choices in that topic still represent just
one event. Results on that sample alone do not establish coverage on other days.
