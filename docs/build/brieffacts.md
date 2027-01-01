# Current affairs beyond names and offices

[The current-affairs writer](../../creator/brieffacts.py) looks for details people
can recognise, such as the placement of an app setting, the capacity of a phone
battery, a rescheduled concert or the price a stock debuted at. It shares the
sentence boundaries, dates and uncertainty checks used by the
[relation writer](patterns.md). Each draft keeps one exact headline or body
sentence as its supporting passage.

## What the rules check

- **Products.** Keep the model and unit together. A story comparing two phones
  can quote two prices and two battery capacities. A pronoun alone cannot identify
  either model. Keep an explicit country count when a service has limited reach.
- **Markets.** Keep the buyer distinct from the investment. Use the price at
  listing for a debut clue, even if the offering price is in the same sentence.
- **Public decisions.** Preserve the difference between a proposed bill, an
  approved plan and a launch. A handover has a named giver and recipient.
- **Places.** Use an explicit route, event venue or other local relation. Reject
  an unknown city label when the [word classes](../../creator/categories.py)
  cannot support it.

The code only returns drafts for individual entries supplied by
[term selection](../../creator/terms.py). Its fixed priorities reward specific
facts. Neither player attempts nor model calls enter the rules.

## Generated examples

The following adaptations credit the original AllIndia.news articles under
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). These examples are
observations from the development run.

| Day in December 2026 | Clue | Answer and article |
| --- | --- | --- |
| 18 | App with SIM Permission under Account on Android | [WHATSAPP](https://allindia.news/news/whatsapp-starts-sim-checks-in-india-ahead-of-1-january-2027-rules/) |
| 18 | Lake in Odisha's Rs 1,573.25 crore restoration plan | [CHILIKA](https://allindia.news/news/odisha-clears-five-year-chilika-lake-restoration-plan-of-rs-1-573/) |
| 19 | SpaceX's proposed orbital data centre | [STARMIND](https://allindia.news/news/spacex-starmind-plan-raises-questions-on-reliance-on-private-satellites/) |
| 19 | Proposed legislation raising public banks' foreign investment cap from 20% to 49% | [BILL](https://allindia.news/news/government-plans-bill-to-raise-foreign-investment-limit-in-public-sector-banks/) |
| 20 | Investor with a $4 billion stake in PepsiCo | [ELLIOTT](https://allindia.news/news/elliott-looks-for-pepsico-board-picks-as-snack-sales-stay-flat/) |
| 20 | V80 FE power pack rated at 7,000mAh | [BATTERY](https://allindia.news/news/vivo-v80-fe-vs-vivo-v80-price-screen-camera-and-battery-compared/) |
| 20 | Smart TV brand offering GTA 6 via Xbox Cloud Gaming in 11 countries | [SAMSUNG](https://allindia.news/news/samsung-tvs-can-stream-gta-6-through-xbox-cloud-gaming/) |

## Development checks on 1 January 2027

Python 3.11.17 and 3.14.7 produced the same ordered drafts from the sealed
editions. All 59 passed the individual [bank checks](../../creator/bank.py).
The previous run produced 60 drafts. The refreshed edition classifies the
[Ahmedabad concert](https://allindia.news/news/arijit-singh-ahmedabad-show-moved-to-24-january-2027/)
as entertainment, so it no longer contributes a current-affairs draft. The added
column compares distinct daily current-affairs answers against the relation
writer alone, before bank selection.

| Day | Stories | Answers | Added | Drafts | Direct | Indirect | Draft digest prefix |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 18 Dec | 10 | 16 | 15 | 16 | 13 | 3 | c6b13f8b8ed1e594 |
| 19 Dec | 15 | 19 | 17 | 22 | 9 | 13 | 3579f79b6004300f |
| 20 Dec | 12 | 19 | 19 | 21 | 9 | 12 | cbb783a1e3c35ce4 |

Across all topics, this writer supplied 15, 17 and 18 distinct daily spellings
missing from both the relation writer and [parsed phrases](../../creator/phrases.py).
Including [gap clues](../../creator/clips.py) in the comparison left 8, 11
and 11 spellings unique to this writer, unchanged from the last run. This comparison
uses raw proposals. The editor requests gaps only for entries classified as names.

With all writers active, the bank kept 16, 20 and 20 current-affairs clues
from this writer. Those 56 clues covered all 16, 19 and 19 daily answers and
included the seven examples above. No trial layouts or plays were used.

Run `python -m unittest tests.test_brieffacts -v` for the 15 synthetic tests.
The code below reproduces the table and comparisons using the sealed editions
and cached sentence analyses.

```python
from collections import Counter
from creator import bank, brieffacts, clips, patterns, phrases, syntax, terms
from news.edition import load, digest
from solver.reader import candidate_spans

for day in ("2026-12-18", "2026-12-19", "2026-12-20"):
    pack = load(day)
    parsed = syntax.load(pack)
    articles = pack["articles"]
    frequency = Counter(w for a in articles for w in {s[0] for s in candidate_spans(a["title"])})
    records, earlier, cues = [], set(), Counter()
    descriptions, gaps = set(), set()
    for article in articles:
        entries = terms.options(article, frequency)
        if not entries:
            continue
        sentences = list(syntax.sentences(article, parsed))
        by_word = phrases.proposals(article, sentences)
        names = {e["answer"] for e in entries if e["kind"] == "name"}
        excerpts = clips.proposals(sentences, names)
        for entry in entries:
            word = entry["answer"]
            relations = patterns.propose(article, entry)
            if relations or by_word.get(word):
                descriptions.add(word)
            if excerpts.get(word):
                gaps.add(word)
            if article["topic"] != "current_affairs":
                continue
            if relations:
                earlier.add(word)
            for draft in brieffacts.propose(article, entry):
                cues[bank._variant(article, entry, draft)["cue"]] += 1
                records.append((article["id"], word, draft))
    stories = {a for a, _, _ in records}
    answers = {w for _, w, _ in records}
    added = answers - earlier
    print(day, len(stories), len(answers), len(added), len(records), cues, digest(records)[:16])
    print("Added across topics", len(answers - descriptions), len(answers - descriptions - gaps))
    compiled = bank.compile_bank(pack, parsed)
    bank.verify(pack, compiled)
    kept = {
        (e["article_id"], e["answer"], v["rule"], v["clue"])
        for e in compiled["candidates"]
        for v in e["variants"]
    }
    matched = kept & {(a, w, d["rule"], d["clue"]) for a, w, d in records}
    print("Retained clues and answers", len(matched), len({w for _, w, _, _ in matched}))
```

The writer abstains on many reports with unfamiliar terminology or facts split
between sentences. A matched price may depend on a particular specification
or date. The evidence check cannot establish uniqueness for human solvers
or settle disagreements between publishers.
