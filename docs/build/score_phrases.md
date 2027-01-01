# When a comma separates games

In [review item 119](review_marks.json), the clue for SEN ended at 21-12.
The [11 December report](https://allindia.news/news/lakshya-sen-beats-world-champion-alex-lanier-to-reach-world-tour-finals/)
gave **21-12, 21-13**. The shortened clue looked like a complete result.
Both reviewers accepted the wording without seeing the article.

The [sentence writer](../../creator/phrases.py) now preserves punctuation
inside a sequence of game scores. It can still trim a venue or a date after
the result. A sequence that exceeds the clue length limit or contains
unsupported punctuation can rule out that wording. The separate
[team result rule](../../creator/patterns.py) only describes a single
margin, so it skips multi-game scores altogether. A comma before another
fixture still ends the first result.

## Practice audit

We compared the writer at `b32e5ec` with this correction using the same
11–20 December news and saved syntax. Both versions generated 1,943 clue
variants in memory. We inspected passages containing multiple numeric
score pairs, including the cited evidence from both 80-entry [wording
review](wording_review.md) sheets.

Only SEN changed. Its direct clue now reads “Lakshya who beat reigning
world champion Alex Lanier 21-12, 21-13”. The same passage, title anchors
and alternative clue remain. Omitting the venue after the complete score
triggers the existing trimming penalty, lowering the wording quality from
0.92 to 0.87 and the candidate quality from 0.937 to 0.910. The other nine
daily banks reproduced exactly.

Three other clues used just one of several scores in their cited sentence.
HAWKS and KITES referred to the same 19-16 match. The 7-6 result belonged
to different teams. MONACO won 6-0 in a sentence that also described a
separate 3-1 match. All three clues retained the correct result.

The [regression tests](../../tests/test_score_phrases.py) use fictional
reports. Run `python -B -m unittest tests.test_score_phrases tests.test_sports_context`
offline. The audit did not select puzzles, play them or alter the earlier
review sheets. News and adapted clues are credited to
[AllIndia.news under CC BY 4.0](../../data/README.md).
