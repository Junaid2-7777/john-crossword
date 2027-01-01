# Writing clues from explicit relations

[The rule writer](../../creator/patterns.py) can draft a clue when one headline or
body sentence supplies both a definition and a distinguishing detail. It runs locally
with the Python standard library. No model, network call, player history or trial
guess enters this step.

## From an article to a draft

1. [Term selection](../../creator/terms.py) supplies eligible words found in both
   headline and body. Call `propose(article, entry)` once for each of them. An empty
   list means the writer abstained.
2. Examine the headline and individual sentences, keeping the original text as
   evidence. Skip sensitive material and many signs of uncertainty or denial.
   Cricket's “not out” has a specific meaning and remains eligible.
3. Bind the participants to their roles. A match result identifies winner, opponent
   and margin. A film can have separate fields for its star, character, language,
   release date and venue. In a purchase, only the acquired company can answer
   “Company acquired by …”. [Word classes](../../creator/categories.py) help label
   places and organisations when the text supports that role.
4. Return a list of records with `clue`, `rule`, `evidence` and `quality`. The last
   field is a fixed editorial preference between 0 and 1. A precise score or dated
   premiere usually ranks above an expansion of initials. Keep the strongest
   version of identical wording, reject competing answers to the same wording in
   one article, and reject answers hidden across spaces or punctuation.
5. [The bank](../../creator/bank.py) independently checks each draft, records source
   offsets, classifies the clue and compares variants from different writers.
   The rule writer caches at most eight stories as immutable strings and tuples.
   Each caller receives fresh dictionaries.

## Examples from the development editions

These clues were generated from the linked AllIndia.news articles, adapted under
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). They illustrate rules
after generation. None is supplied to the writer as an answer or a stored clue.

| Date in December 2026 | Rule | Clue in the bank | Answer and source |
| --- | --- | --- | --- |
| 18 | Role | Kansas City Chiefs quarterback Patrick | [MAHOMES](https://allindia.news/news/mahomes-hamstring-improves-ahead-of-chiefs-game-against-patriots/) |
| 18 | Apposition | Last name of WWE wrestler Cruz | [MONTANA](https://allindia.news/news/cruz-montana-thanks-australia-and-new-zealand-fans-after-first-wwe-tour/) |
| 18 | Opponent | Adelaide side that lost to Melbourne Stars by five wickets | [STRIKERS](https://allindia.news/news/maxwell-fifty-gives-stars-tense-five-wicket-win-over-strikers/) |
| 18 | Purchase | Company acquired by IBM for $4.6 billion | [APPTIO](https://allindia.news/news/ibm-bought-apptio-founded-by-former-ibm-coder-sunny-gupta/) |
| 19 | Running time | Medium of The Dragon Letter, a 14-minute short | [FILM](https://allindia.news/news/ladakhi-short-film-the-dragon-letter-enters-oscar-shortlist/) |
| 19 | Planned return | Rajinikanth's 2016 film due back in cinemas on December 31 | [KABALI](https://allindia.news/news/kabali-back-in-cinemas-worldwide-on-december-31/) |
| 20 | Screening | Preview the King cast watched on Burj Khalifa | [TRAILER](https://allindia.news/news/king-trailer-shown-on-burj-khalifa-as-shah-rukh-khan-and-suhana/) |

## Checks on 1 January 2027

All three sealed practice editions had zero missing pages. Counts below cover every
eligible article and word pair before the bank screens headlines or selects
variants. One answer may recur in several articles. Each answer counts once per
day in the distinct column. All 190 drafts passed the bank's individual evidence
and formatting checks.

| Day | Eligible pairs | Stories yielding clues | Distinct answers | Drafts | Direct | Indirect | Draft digest prefix |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 18 Dec | 488 | 47 | 72 | 86 | 25 | 61 | d6fff175ab4db498 |
| 19 Dec | 411 | 37 | 46 | 59 | 24 | 35 | 8a043cd5b4a5e12b |
| 20 Dec | 295 | 24 | 39 | 45 | 31 | 14 | b474b3e76ae3486d |

The previous run produced 195 drafts. The writer now skips sales and box office
figures when a report mentions blocked seats or flags other qualifications.
That removed three direct clues on 18 December and two on 19 December. KING
dropped out of this writer's answers on both days. AVENGERS and DOOMSDAY
retained clues about the title on 18 December. The 20 December digest stayed
the same.

With all writers active, the bank kept 75, 45 and 39 relation clues for 71, 44
and 39 distinct answers, respectively. These totals include all seven examples
above. The bank can keep two clues per answer, one direct and one indirect.

Python 3.11.17 and 3.14.7 produced the same ordered draft digests. Run
`python -m unittest tests.test_patterns -v` for 15 invented tests without news
files. The measurement below uses the three local editions under `data/news`
and their cached sentence analyses for the final bank comparison.

```python
from collections import Counter

from creator import bank, patterns, syntax, terms
from news.edition import load, digest
from solver.reader import candidate_spans

for day in ("2026-12-18", "2026-12-19", "2026-12-20"):
    pack = load(day)
    pages = pack["articles"]
    frequency = Counter(w for a in pages for w in {s[0] for s in candidate_spans(a["title"])})
    pairs, records, cues = 0, [], Counter()
    for article in pages:
        for entry in terms.options(article, frequency):
            pairs += 1
            for draft in patterns.propose(article, entry):
                cues[bank._variant(article, entry, draft)["cue"]] += 1
                records.append((article["id"], entry["answer"], draft))
    stories = {a for a, _, _ in records}
    answers = {w for _, w, _ in records}
    print(day, pairs, len(stories), len(answers), len(records), cues, digest(records)[:16])
    compiled = bank.compile_bank(pack, syntax.load(pack))
    bank.verify(pack, compiled)
    kept = {(e["article_id"], e["answer"], v["rule"], v["clue"])
            for e in compiled["candidates"] for v in e["variants"]}
    matched = kept & {(a, w, d["rule"], d["clue"]) for a, w, d in records}
    print("Retained clues and answers", len(matched), len({w for _, w, _, _ in matched}))
```

## Limits of the evidence

Inspection caught a boxing score treated as a team result, a ministerial title
parsed as a personal name and wording that appeared to ask for a movie title
when the intended answer was FILM. The writer now excludes individual bouts,
blocks titles inside names and asks for the medium explicitly. The tests include
those cases.

The rules cover a narrow range of English constructions. They can miss a
relationship expressed across sentences, a transliterated name or a title with
unusual punctuation. First and last refer to the order in print. A report may
give no evidence that this order matches given and family names. Earlier or later
sentences may qualify a statement, and a different paraphrase can still admit
another answer. An exact supporting passage makes these choices inspectable.
The counts measure coverage and repeatability. Human enjoyment and factual
accuracy beyond the credited reports remain unmeasured.
