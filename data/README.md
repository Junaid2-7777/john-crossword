# Reading editions

**No separate download is needed.** A normal checkout contains the inputs for `python run.py`. Open **News** for the full article, the clues linked to its passages and the topic that controls reader access. Select a run to inspect its exact reading set.

| Purpose | Dates | Indexed | Retained | Body words | Answers | Clue variants |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Practice | 11–20 Dec 2026 | 5,976 | 3,178 | 884,754 | 1,628 | 1,940 |
| Training | 21–25 Dec 2026 | 3,064 | 1,617 | 443,563 | 735 | 820 |
| Follow-up | 26–27 Dec 2026 | 920 | 469 | 125,434 | 206 | 237 |
| [Extra comparison](../docs/build/transfer.md) | 30–31 Dec 2026 | 1,223 | 615 | 166,826 | 174 | 194 |
| Final puzzles | 28–29 Dec 2026 and 1 January 2027 | 1,755 | 919 | 250,075 | 303 | 339 |
| **Total** | 22 dates | 12,938 | 6,798 | 1,870,652 | 3,046 | 3,530 |

The backup edition was used after both January 2 inventories proved ineligible. The author had seen some January 1 headlines during discovery. The engine first used that edition after training. See the [capture record](../docs/build/date_decision.json).

Each date contributes once, regardless of how many trials use it. Answer and clue counts sum the daily candidate banks before grid search. The same answer can occur on several dates. Retention depends on [source and eligibility checks](../docs/build/news.md). The dashboard also lists exclusion counts for each edition.

The extra comparison has its own schedule and proof records. You can read its articles in News, but the two dates never enter practice, training, follow-up or the final run.

| Directory | What it supplies |
| --- | --- |
| `news/` | Credited articles, source timestamps, references and topic assignments |
| `syntax/` | Saved sentence and grammar analysis used to rebuild each clue bank offline |
| `banks/` | Candidate answers, clue variants and offsets into the corresponding article text |
| `results/` | Published run indexes, replay data and proof receipts |

## Text and attribution

Each file under `news/` is a gzip-compressed JSON snapshot. It includes the title, full **Regular mode** text, publication and update times, source page URL and reference links for each included story. The standfirst appears once unless it is already in the text. Citation numbers, headings and extra spaces have been removed. The assigned topics, extracted terms, clues and puzzle layouts are our adaptations.

The original writing belongs to [AllIndia.news](https://allindia.news/). Their [reuse notice](https://allindia.news/license/) covers original stories under [Creative Commons Attribution 4.0](https://creativecommons.org/licenses/by/4.0/). Every article has its own credit link in `articles[].url`. The app exposes these even for stories that do not make the crossword. This material is separate from the repository's MIT software licence. No endorsement is implied.

We restrict collection to original English articles with a matching byline. We exclude embedded assets, detected quotations and personal contact details. We retain **links** to references. Linked reports, syndicated feeds, art and third-party material remain with their respective owners. A checked date and a link establish provenance. The publisher can make mistakes and its live story may later change.

Run `python -m news.acquire YYYY-MM-DD` for a private raw cache and `python -m news.edition YYYY-MM-DD` to prepare a local edition. Use an actual available date in those commands. The second step refuses to replace an existing edition with different content. Normal play is fully offline.
