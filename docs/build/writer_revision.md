# A second edit of the practice clues

The [masked review](editorial_review.md) identified a horse described as a person, three missing job qualifications, four ambiguous matches and a handful of awkward phrases. The response changes the writer. The player, target, layout generator, score function, update rules and priors stay fixed. No training or test articles were available when these edits were made.

## Differences across the ten dates

I compared every entry by date, spelling, article ID and printed wording against the ten original banks at [727d526](https://github.com/Junaid2-7777/john-crossword/commit/727d526). Both versions used exactly the same 3,178 articles and cached English parses. The engine and data belong together, so results from one revision should never be resumed under the other.

| Quantity | Original | Revised |
| --- | ---: | ---: |
| Date and answer pairs | 1,629 | 1,630 |
| Retained wordings | 1,936 | 1,943 |
| Answers with two wording options | 307 | 313 |
| More direct | 1,297 | 1,298 |
| Less direct | 639 | 645 |
| Articles represented in the bank | 884 | 886 |

1,628 date and answer pairs remained in both. Each retained the same article ID. Of those, 60 entries changed in wording, choice of variants or metadata. 1,875 printed clues matched the earlier text for the same date and answer. A reverse coach clue implied the wrong job status and was dropped. Two explicit state intention clues added KARNATAKA on 13 December and KERALAM on 15 December.

The limited comparison identifies changed inputs. It cannot measure whether humans enjoy a puzzle or whether learning helped. The second [large trial schedule](scale.md) separately measures the combined effect of these edits. Even a small change to an answer list can alter the available grids. A difference between revisions cannot be attributed to one corrected sentence.

## What a reader will notice

- [Roles](role_guard.md) preserve a prior position, an announced departure or an acting appointment when supported. In a sentence about two schools, the writer preserves the qualification across the coordinated names. The [sports writer](sports_context.md) looks for an attached stage, venue, competition or batting detail.
- In a sports report that mentions horses, a two-word name in the headline can match an explicit rider in the body. The name then loses its person label. “Before Hammer in the name of the horse Nazil rode” gives the reader both a name fragment and a way to check [the workout report](https://allindia.news/news/midnight-hammer-leads-the-way-in-mumbai-morning-track-work/). A report of childhood near a town and region supports a place clue without asserting birthplace.
- A named cast distinguishes short film titles. The writer keeps a rental date only when the phrase belongs to that title and service in the same sentence. A later title on a different service cannot lend it rental status. For example, [a streaming roundup](https://allindia.news/news/ramayana-and-call-me-bae-season-2-lead-new-ott-releases/) yielded “Word before ‘Part One’ in a rental on JioHotstar from December 17”.
- Numerical limits keep their currency, extent and proposal status. In a title-cased proposal the writer can lower a common adjective next to “rules”. A legislative session can keep both endpoints and the number of sittings. A planning headline can identify the subject as a state without implying its plan was approved.

The examples adapt AllIndia.news original reporting under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Each retained variant points to the exact title or body span in the article. Rules cannot interpret every contextual ambiguity. No named answer or date override is used.

## Checks

Run `python -B -m unittest tests.test_role_guard tests.test_sports_context tests.test_readability`. Test fixtures include a racehorse tagged as a person, uncertain reporting, partial locations, director credits and an unrelated rental listing. The original review sheets can be replayed at `727d526`. Running the helper on this revision measures a different set of choices.
