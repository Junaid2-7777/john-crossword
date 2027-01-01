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
   The rule writer keeps separate caches for relations and shared names. Each
   holds at most eight stories. Callers receive fresh dictionaries.

### When people share a name

The writer describes a name's printed order without assigning a family name.
When an action identifies the person, the clue can pair the other part of the
name with that action. If two full names share a word, the writer looks for a
single matching pair of adjacent name parts in the headline and supporting
sentence. A bare shared surname cannot settle which person the story means.

[Parsed descriptions](../../creator/phrases.py) use the same check for people.
[Gap clues](../../creator/clips.py) also cover products and places. They require
two conflicting pairs tagged as people before applying the name check. This
avoids treating one mistaken tag on a brand as proof of a name collision.
Gap clues also skip requests for comment and vague institutional attribution.

### When a sentence needs more context

Two stories on 18 December described three-day festivals in Vijayawada.
One was a [property fair](https://allindia.news/news/amaravati-property-festival-opens-in-vijayawada-for-three-days/).
The other listed film screenings and book talks. The writer now prefers
activities or an explicit event date to duration alone. For sport it can
keep the league, the host's opponent or the age group and competition in a
final. A contract clue must keep the player, team and value together.

The bank also skips monetary excerpts in stories that flag blocked seats.
The scheduled release of a film can still support a date clue. A value that
depends on whether blocked seats count can make a poor definition.

[Term selection](../../creator/terms.py) screens the title and the first 380
body characters broadly. A second, narrower check reads the whole article for
violence or serious allegations before any writer can promote it. This caught
gaps about a drone strike and about a disputed fertility case. A labour strike
alone remains eligible. The narrower check can still exclude figurative uses
of violent words and miss an allegation explained across separate sentences.

## Examples from the development editions

These clues were generated from the linked AllIndia.news articles, adapted under
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). They illustrate rules
after generation. None is supplied to the writer as an answer or a stored clue.

| Date in December 2026 | Rule | Clue in the bank | Answer and source |
| --- | --- | --- | --- |
| 18 | Role | Kansas City Chiefs quarterback Patrick | [MAHOMES](https://allindia.news/news/mahomes-hamstring-improves-ahead-of-chiefs-game-against-patriots/) |
| 18 | Apposition | After Cruz in the WWE wrestler's name | [MONTANA](https://allindia.news/news/cruz-montana-thanks-australia-and-new-zealand-fans-after-first-wwe-tour/) |
| 18 | Bowling | Shivam who took four for 49 | [DUBE](https://allindia.news/news/dube-takes-four-as-mumbai-beat-jammu-and-kashmir-in-vijay-hazare/) |
| 18 | Opponent | Adelaide side that lost to Melbourne Stars by five wickets | [STRIKERS](https://allindia.news/news/maxwell-fifty-gives-stars-tense-five-wicket-win-over-strikers/) |
| 18 | Purchase | Company acquired by IBM for $4.6 billion | [APPTIO](https://allindia.news/news/ibm-bought-apptio-founded-by-former-ibm-coder-sunny-gupta/) |
| 18 | Programme | Vijayawada festival with film screenings and book talks | [AVAKAI](https://allindia.news/news/avakai-festival-brings-cinema-books-and-music-to-vijayawada/) |
| 19 | Running time | Medium of The Dragon Letter, a 14-minute short | [FILM](https://allindia.news/news/ladakhi-short-film-the-dragon-letter-enters-oscar-shortlist/) |
| 19 | Planned return | Rajinikanth's 2016 film due back in cinemas on December 31 | [KABALI](https://allindia.news/news/kabali-back-in-cinemas-worldwide-on-december-31/) |
| 19 | Scheduled release | Shah Rukh Khan's action thriller due out on 24 December | [KING](https://allindia.news/news/shah-rukh-khan-film-king-crosses-rs-8-crore-in-advance-sales/) |
| 19 | Director and release | Nitesh Tiwari film released on November 5 | [RAMAYANA](https://allindia.news/news/ramayana-day-44-box-office-numbers-differ-across-trackers/) |
| 19 | Fixture | LaLiga leaders hosting Real Sociedad | [BARCELONA](https://allindia.news/news/barcelona-and-real-madrid-play-laliga-matchday-18-fixtures/) |
| 20 | Printed order | After Nara in the HRD minister's name | [LOKESH](https://allindia.news/news/naidu-lokesh-to-attend-yemmiganur-school-meet-on-22-december/) |
| 20 | Screening | King preview shown on Burj Khalifa | [TRAILER](https://allindia.news/news/king-trailer-shown-on-burj-khalifa-as-shah-rukh-khan-and-suhana/) |
| 20 | Margin | India won the U-19 Women's Asia Cup final by 65 of these | [RUNS](https://allindia.news/news/india-u-19-women-beat-sri-lanka-by-65-runs-to-win/) |

## Checks on 1 January 2027

All three sealed practice editions had zero missing pages. Counts below cover every
eligible article and word pair before the bank screens headlines or selects
variants. One answer may recur in several articles. Each answer counts once per
day in the distinct column. All 189 drafts passed the bank's individual evidence
and formatting checks.

| Day | Eligible pairs | Stories yielding clues | Distinct answers | Drafts | Direct | Indirect | Draft digest prefix |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 18 Dec | 483 | 46 | 71 | 85 | 23 | 62 | 98de822873e4fc11 |
| 19 Dec | 411 | 38 | 46 | 57 | 24 | 33 | 6452f1f5ea5dd91b |
| 20 Dec | 302 | 24 | 39 | 47 | 32 | 15 | ac0c35c0debfee23 |

With all writers active, the bank kept 74, 45 and 41 relation clues for 70, 44
and 39 distinct answers, respectively. These totals include all fourteen examples
above. The bank can keep two clues per answer, one direct and one indirect.

The previous practice run had 191 drafts and 156, 172 and 127 distinct daily
answers across all writers. The new daily totals are 154, 171 and 132. Both
the underlying article classifications and the editorial rules changed, so
the difference cannot be attributed to one filter.

Python 3.11.17 and 3.14.7 produced the same ordered draft digests. Run
`python -m unittest tests.test_patterns tests.test_wording -v` for 29 synthetic
tests. The measurement below uses the three local editions under `data/news`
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
    kept = {
        (e["article_id"], e["answer"], v["rule"], v["clue"])
        for e in compiled["candidates"]
        for v in e["variants"]
    }
    matched = kept & {(a, w, d["rule"], d["clue"]) for a, w, d in records}
    print("Retained clues and answers", len(matched), len({w for _, w, _, _ in matched}))
    print("All writers", compiled["stats"]["answers"])
```

## Limits of the evidence

Inspection caught a boxing score treated as a team result, a ministerial title
parsed as a personal name and wording that appeared to ask for a movie title
when the intended answer was FILM. The writer now excludes individual bouts,
blocks titles inside names and asks for the medium explicitly. The tests include
those cases.

The rules cover a narrow range of English constructions. They can miss a
relationship expressed across sentences, a transliterated name or a title with
unusual punctuation. The name check can miss people who share two adjacent
name parts or whose names the parser fails to recognise. Earlier or later
sentences may qualify a statement, and a different paraphrase can still admit
another answer. An exact supporting passage makes these choices inspectable.
The counts measure coverage and repeatability. Human enjoyment and factual
accuracy beyond the credited reports remain unmeasured.
