# Which stories get a full reading?

**The clearest gap is current affairs coverage.** In a balanced sample of
200 practice reports, two AI reviewers both picked the engine's topic first
on 163 reports. Of 50 reports the engine left in Other, both reviewers put
26 in Current affairs. A report in Other contributes its headline to every
reader, but none of the three gets its body.

For example, both reviewers classified a [US decision on the H-1B wage rule](https://allindia.news/news/us-labor-department-rejects-nasscom-plea-on-h-1b-wage-rule/)
as current affairs (item 19). The engine left it in Other. In the other
direction, the engine classified [a minister opening a mobile library](https://allindia.news/news/tamil-nadu-minister-launches-mobile-library-for-chennai-readers/)
as current affairs (148). Both reviewers picked Other.

## What the reviewers saw

Two separate sessions of the same AI model received one mixed list. Each
item gave a number, the title and the first 360 characters of the local
article body. We withheld the source desk, both computer labels, the reason
for inclusion and each other's ratings. The [classifier](../../news/topics.py)
can also use the rest of the text and the publisher's desk.

Each reviewer picked one primary subject a reader would recognise and could
add one independently plausible alternative. A mention alone was insufficient.

- **S** covers sports, competitions, teams and players in their sporting role.
- **E** covers films, music, shows, celebrities and online performers.
- **C** covers politics, government, business, finance and technology.
- **O** covers remaining news. A dash in the alternate field means no second choice.

The reviewers agreed on the primary topic of 198 of 200 sampled stories and
all 27 additional stories with changed labels. “Both C”, for example, counts
reports where both picked current affairs first. An exact pair means they
agreed on both the primary and the alternate, including an absent alternate.

| Assignment | N | Both S | Both E | Both C | Both O | Same primary | Exact pair |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Sports | 50 | 47 | 0 | 2 | 0 | 49 | 48 |
| Entertainment | 50 | 0 | 46 | 2 | 2 | 50 | 49 |
| Current affairs | 50 | 0 | 0 | 48 | 2 | 50 | 50 |
| Other | 50 | 0 | 1 | 26 | 22 | 49 | 48 |
| Balanced | 200 | 47 | 47 | 78 | 26 | 198 | 195 |
| Changed | 27 | 8 | 7 | 6 | 6 | 27 | 27 |

## How often the assigned subject matched

The first three count columns require the assigned subject to be the primary
choice. The final three also accept a reviewer's alternate. “Both” requires a
match for each reviewer on the same report. Each group of 50 uses the revised
assignment. The two rows at the bottom compare the two assignments on the
same additional 27 reports. They are separate from the balanced sample.

| Assignment | N | A | B | Both | A incl. alt. | B incl. alt. | Both incl. alt. |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Sports | 50 | 47 | 47 | 47 | 49 | 49 | 49 |
| Entertainment | 50 | 46 | 46 | 46 | 49 | 48 | 48 |
| Current affairs | 50 | 48 | 48 | 48 | 49 | 49 | 49 |
| Other | 50 | 22 | 23 | 22 | 31 | 31 | 31 |
| Balanced | 200 | 163 | 164 | 163 | 178 | 177 | 177 |
| Changes before | 27 | 3 | 3 | 3 | 7 | 7 | 7 |
| Changes after | 27 | 23 | 23 | 23 | 24 | 24 | 24 |

The 27 changes were mixed. The new rules placed a [quiz show featuring
anecdotes about a cricketer](https://allindia.news/news/amitabh-bachchan-uses-dhoni-and-rajinikanth-stories-to-encourage-kbc-contestant/)
in entertainment (87) and a [football federation election](https://allindia.news/news/patel-asks-aiff-voters-to-follow-conscience-in-presidential-race/)
in sports (194). Both reviewers agreed. For a [Madurai trade fair](https://allindia.news/news/madurai-hosts-15th-yescon-and-yesmart-trade-expo/)
(89), they preferred the original current affairs assignment. On [limits on
filling pools with drinking water](https://allindia.news/news/bengaluru-water-board-repeats-curbs-on-cauvery-drinking-water-for-pools/)
(71), both chose current affairs. The original assignment was sports and the
revision used Other.

Here each column counts which version matched that reviewer on the changed
stories. A primary label and its alternative can cover both versions.

| Rule and reader | Revised only | Original only | Both | Neither |
| --- | ---: | ---: | ---: | ---: |
| Primary A | 23 | 3 | 0 | 1 |
| Primary B | 23 | 3 | 0 | 1 |
| Incl. alternate A | 19 | 2 | 5 | 1 |
| Incl. alternate B | 19 | 2 | 5 | 1 |

## Sample and limits

Both editions of **11–20 December 2026** kept 3,178 reports. The original
at [b32e5ec](https://github.com/Junaid2-7777/john-crossword/commit/b32e5ec)
and the revision shared 3,176 dated article IDs with identical text.
Deduplication kept a different representative for each of two stories on
15 December. Those replacements are outside the comparison of label changes.

We took the first 50 in each revised subject after sorting by the SHA-256
digest of `[0, date, article_id]` in the project's canonical JSON format.
We added every shared report with a different assigned topic. None of those
27 appeared in the 200. The final ordering uses `[1, date, article_id]`.
Each story was rated once by each reviewer.

These counts describe agreement on practice material. Equal group sizes
give extra weight to small subjects. The 27 cases were selected precisely
because their labels changed. Two sessions of one model can share the same
blind spots. Disagreement alone does not establish a mistake, and this
study estimates neither human preferences nor accuracy on future editions.
No rating changed an assignment, classifier rule or puzzle score.

## Verify offline

Run `python -B -m tools.subject_review --check` at the repository root.
The [checker](../../tools/subject_review.py) verifies the classifier's LF
source digest and recomputes each practice subject and its evidence.
It reconstructs the earlier topic list from the saved differences, checks
both editions' ordered IDs, text hashes and topics, rebuilds the masked list,
and verifies each set of ratings and all three tables. The optional
`--original PATH` also reads the original checkout's `data` directory
directly. The classifier digest for this study is
`213504350f14f7078f29cf50db77fb02e9e5a40ff00cd43a166f0510ec369007`.

The [item ledger](subject_marks.json) contains the assignment and review
labels, sample memberships, article IDs and original links, plus the two
pairs of replacement articles. The news comes from
[AllIndia.news](https://allindia.news/license/) under
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). We added topic
annotations to the local reading editions.
