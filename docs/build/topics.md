# Which readers get the full article?

All three see each headline. [The referee](../../solver/referee.py) adds the body only for the matching specialist. A classification error can therefore change the evidence a reader receives. Each report has one primary subject, even when the news spans several desks.

[The classifier](../../news/topics.py) counts distinct words and adjacent word pairs in the title, first 360 body characters and whole body, weighted 3, 2 and 1. A matching desk adds one point. An entertainment desk with a film, concert or similar production cue adds two more. This keeps incidental references to earnings or a summit from dominating arts coverage. A stock acquisition on the same desk can still go to current affairs.

Only the classification copy masks phrases shaped like publication names. The player still reads the original credited text in the [edition](news.md). An ambiguous term such as *coach* needs corroboration outside its desk. *Shares* carries no finance weight when the opening suggests photo sharing.

A strong decision needs a unique winner, four points and evidence in the headline or opening. With weak or late evidence, a streamer headline can indicate entertainment. An entertainment desk needs a substantive cue anywhere in the story. A sports desk needs a game cue up front or two substantive signals. Remaining uncertainty goes to headlines only. The dashboard lists up to five signals per story.

## Development check

Reclassifying the 853 reports retained on 18–20 December at revision `2c08fc9` changed 51 primary subjects. Two of those 51 had previously supplied eligible clues. A concert postponed during a summit moved from current affairs to entertainment. A wearable display credited to a sports outlet moved from sports to current affairs. Rebuilding from the original cache kept 852 stories because duplicate selection also considers subject. Estimating accuracy would require independent labels.

Publisher names can still resemble genuine subjects. Celebrity news may lack identifying words. The full article rule follows the assigned subject even if another assignment is reasonable. No play outcomes entered these decisions. Run `python -B -m unittest tests.test_topics tests.test_news` for synthetic access and publication checks.
