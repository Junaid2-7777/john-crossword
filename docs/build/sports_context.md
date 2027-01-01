# Identifying the fixture in a sports clue

The December practice review flagged four team clues. An opponent and a result
left readers with several plausible teams. The [result writer](../../creator/patterns.py)
now keeps one identifying detail attached to the margin in the same headline or
sentence. This applies to `sports_result` and `run_margin`.

## What the writer accepts

- A named competition, including a group match, qualifier or knockout round.
  A phrase describing how the team finished the league or group phase can also
  identify the competition. Reaching a future final does not establish that the
  reported match was the final.
- A named ground after “at”, or a stage explicitly tied to the sport. The
  writer keeps divisions such as women's and men's when the phrase gives them.
- With a run or wicket margin, a numbered match, the format of a series that
  was levelled, or a complete batting clause. “Ford hits 109” becomes “Ford
  scored 109”. “Ford hit 109 sixes” fails that check.

At [the wording checkpoint](https://github.com/Junaid2-7777/john-crossword/commit/b32e5ec)
the writer stopped at a comma or semicolon after the result. The later
[score safeguard](score_phrases.md) protects multi-game results. Each team gets its
own length and answer check. If the extra words reveal that answer, push the
clue past 14 words or reach 100 characters, the short wording survives. A
contextual draft gets 0.01 more editorial priority so the editor can prefer it
to a bare result in another sentence. The existing named final template for
run margins takes precedence. The bank still derives each cue from the title
and stores offsets for the actual supporting text.

## Examples from the compiled practice banks

These clues adapt AllIndia.news reports under
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Each answer links
to its source. The two Bengal clues use separate passages.

| December 2026 | Clue | Answer | Evidence |
| --- | --- | --- | --- |
| 14 | Side that beat Bournemouth 4-1 at the Emirates Stadium | [ARSENAL](https://allindia.news/news/odegaard-double-helps-arsenal-go-six-points-clear/) | Body |
| 14 | Side that beat Delhi by 24 runs in the Vijay Hazare Trophy | [GOA](https://allindia.news/news/khutkars-94-helps-goa-defeat-delhi-by-24-runs/) | Body |
| 16 | Side that lost to Karnataka by one run as Smaran scored 115 | [BENGAL](https://allindia.news/news/karnataka-beat-bengal-by-one-run-as-smaran-hits-115/) | Title |
| 16 | Side that lost to Karnataka by one run in the Vijay Hazare Trophy | [BENGAL](https://allindia.news/news/karnataka-beat-bengal-by-one-run-as-smaran-hits-115/) | Body |
| 17 | India beat Sri Lanka by 96 of these in the second ODI | [RUNS](https://allindia.news/news/rohits-179-helps-india-beat-sri-lanka-by-96-runs-to-level/) | Body |
| 18 | Side that beat India 2-1 in the men's team squash semifinal | [FRANCE](https://allindia.news/news/france-edge-india-2-1-in-squash-world-team-championships-semifinal/) | Body |
| 18 | Side that beat Lincoln Red Imps 6-0 in the Conference League | [MONACO](https://allindia.news/news/real-madrid-reach-copa-del-rey-last-16-monaco-top-conference-league/) | Body |

## Development check on 1 January 2027

At that wording checkpoint I compiled all ten editions for 11–20 December twice
in memory with the same parsed stories, first disabling the context helper and
then enabling it. Both passes covered 3,178 articles and kept the same 1,630
date and answer pairs with the same source article for each one. All ten new
banks passed `bank.verify`. I checked the selected wording against the cited
spans. No data files were written and no puzzles were played.

| Selected variants | Without added context | With added context |
| --- | ---: | ---: |
| Team result | 17 | 18 |
| Run margin | 8 | 8 |
| Direct across these two rules | 21 | 17 |
| Indirect across these two rules | 4 | 9 |

Of the original 25 dated answers using these rules, 24 gained contextual
wording. The remaining one already named a U-19 final. The second Bengal
passage accounts for the extra team result. Four clues changed from direct
to indirect because a smaller share of their words also appear in the title.
On 20 December this left room for three additional direct alternatives from
other rules, a typed subject and two headline gaps. These counts describe
available variants only. They do not establish any effect on player performance.

## Reproduction

Run the [synthetic checks](../../tests/test_sports_context.py) with
`python -B -m unittest discover -s tests -p test_sports_context.py`.
The following Python snippet isolates the writer from other edits in the same
checkout. It reads only the cached development editions and their syntax.

```python
from collections import Counter
from unittest.mock import patch
from creator import bank, patterns, syntax
from engine.library import DEVELOPMENT
from news import edition

totals = [Counter(), Counter()]
for day in DEVELOPMENT:
    pack = edition.load(day)
    parsed = syntax.load(pack)
    with patch.object(patterns, "_match_context", return_value=""):
        patterns._extract.cache_clear()
        before = bank.compile_bank(pack, parsed)
    patterns._extract.cache_clear()
    after = bank.compile_bank(pack, parsed)
    bank.verify(pack, after)
    owners = []
    for total, compiled in zip(totals, (before, after), strict=True):
        entries = compiled["candidates"]
        owners.append({e["answer"]: e["article_id"] for e in entries})
        total.update(articles=len(pack["articles"]), answers=len(entries))
        for entry in entries:
            for variant in entry["variants"]:
                if variant["rule"] in {"sports_result", "run_margin"}:
                    total.update([variant["rule"], variant["cue"]])
    assert owners[0] == owners[1]
print(*totals, sep="\n")
```
