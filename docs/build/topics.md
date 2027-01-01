# Which readers get the full article?

All three see each headline. [The referee](../../solver/referee.py) adds the body only for the matching specialist. A classification error can therefore change the evidence a reader receives. Each report has one primary subject, even when the news spans several desks.

[The classifier](../../news/topics.py) counts distinct words and adjacent word pairs in the title, first 360 body characters and whole body, weighted 3, 2 and 1. A matching desk adds one point. An entertainment desk with a film, concert or similar production cue adds two more. This keeps incidental references to earnings or a summit from dominating arts coverage. A stock acquisition on the same desk can still go to current affairs.

Only the classification copy masks phrases shaped like publication names. The player still reads the original credited text in the [edition](news.md). An ambiguous term such as *coach* needs corroboration outside its desk. *Shares* carries no finance weight when the opening suggests photo sharing.

A strong decision needs a unique winner, four points and evidence in the headline or opening. With weak or late evidence, a streamer headline can indicate entertainment. An entertainment desk needs a substantive cue anywhere in the story. A sports desk needs a game cue up front or two substantive signals. Remaining uncertainty goes to headlines only. The dashboard lists up to five signals per story.

## Development check

Reclassifying the 853 reports retained on 18–20 December at revision `2c08fc9` changed 51 primary subjects. Two of those 51 had previously supplied eligible clues. A concert postponed during a summit moved from current affairs to entertainment. A wearable display credited to a sports outlet moved from sports to current affairs. Rebuilding from the original cache kept 852 stories because duplicate selection also considers subject. Estimating accuracy would require independent labels.

Publisher names can still resemble genuine subjects. Celebrity news may lack identifying words. The full article rule follows the assigned subject even if another assignment is reasonable. No play outcomes entered these decisions. Run `python -B -m unittest tests.test_topics tests.test_news` for synthetic access and publication checks.

## Context checks before the formal run

A second review found a political league, a historical century and two online performers trading jabs in the wrong reading sets. A repeated word can earn points in the title, the opening and the complete article. The three fields overlap. Repetition alone can therefore amplify a mistake.

The classifier now needs game context or a specialist desk before treating *league*, *century* or *stadium* as a sporting signal. Stock or trade vocabulary must support *trade* and *shares* outside business and technology. The rules also handle camera traps, swimming pool restrictions, guest appearances on a quiz show and staff roles in professional sport. These rules apply before solving. [The tests](../../tests/test_topics.py) check both the subject and the evidence that reaches each reader.

Rebuilding all ten editions from the same 5,976 pages yielded 3,178 reports with 884,754 body words and 9,056 publisher citations. Of the 3,176 reports in common with [the wording revision](https://github.com/Junaid2-7777/john-crossword/commit/b32e5ec), 27 changed topic. The other two selected stories replaced earlier versions about the same events in the 15 December edition. The new distribution is 546 sports, 162 entertainment, 1,687 current affairs and 783 headline-only reports.

The [blinded topic review](subject_review.md) includes every one of the 27 changes and 200 other stories from these editions. The clearest remaining limitation is that the vocabulary misses some government, policy and economic reports. A conservative label denies everyone the full report. An incorrect specialist label can instead give a reader material outside its brief. The study does not measure agreement with human labels.
