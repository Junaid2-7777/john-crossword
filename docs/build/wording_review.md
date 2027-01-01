# Which clues got clearer?

**Two AI reviewers left 61 of 80 revised clues unflagged, up from 58 of 80.**
The difference came from nine cases where the creator picked a new clue for
the same answer in the same article. Five lost their flags and one gained a
flag. On the 49 answers unique to each version the revised set had one fewer
clue that passed both reviews.

## Where the difference came from

Here “clear” means neither reviewer raised a concern. We matched answers by
date and spelling, even if they moved to a different place in the grid.

| Dated answers | N per sheet | Original clear | Revised clear |
| --- | ---: | ---: | ---: |
| Same wording | 22 | 20 | 20 |
| New wording | 9 | 4 | 8 |
| One sheet only | 49 | 34 | 33 |

The examples below adapt [AllIndia.news](https://allindia.news/license/)
reports under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
The item numbers refer to the [ratings and source records](review_marks.json).

| Items | Answer and source | What changed |
| --- | --- | --- |
| 77 → 87 | [ARSENAL](https://allindia.news/news/odegaard-double-helps-arsenal-go-six-points-clear/) | “Side that beat Bournemouth 4-1” gained “at the Emirates Stadium”. Both reviewers thought the ground distinguished the team. |
| 36 → 105 | [BENGAL](https://allindia.news/news/karnataka-beat-bengal-by-one-run-as-smaran-hits-115/) | Smaran's 115 anchored a one-run loss to Karnataka. Both specificity flags cleared. |
| 84 → 23 | [FRANCE](https://allindia.news/news/france-edge-india-2-1-in-squash-world-team-championships-semifinal/) | The score against India now identifies a men's team squash semifinal. Both specificity flags cleared. |
| 100 → 6 | [RBI](https://allindia.news/news/rbi-proposes-easier-rules-for-early-withdrawal-of-nbfc-deposits/) | Changing “Easier” to “easier” mid-clue removed both readability flags. |
| 108 → 127 | [KANNADA](https://allindia.news/news/kannada-film-father-to-release-on-january-1-2027/) | Naming the genre and two actors in *Father* gave both reviewers a stronger lead than the release date. |
| 80 → 57 | [SOFTBANK](https://allindia.news/news/softbank-bought-and-sold-skyvault-after-concerns-about-alice-huang-links/) | A headline gap replaced a clue about the chief executive. Reader B found the timing ambiguous. Did “after” apply to both the purchase and sale? |

The three other changes, RUNS, ODISHA and KING, drew no flags in either
version. Even a more detailed match clue can divide opinion. For
[PAKISTAN](https://allindia.news/news/fatima-sana-stars-as-pakistan-beat-west-indies-in-first-odi/)
(item 11), reader B accepted the series opener, West Indies and the five-wicket
margin. Reader A wanted the venue or series to narrow the eight-letter field.

## Blind review

We took all eight adaptive clues on each of **11–20 December 2026** from
each version. Both used the [earlier practice procedure](editorial_review.md)
with two five-day runs, full editions, full layout search and seeds of zero.
Both versions were fixed before these ratings. No rating fed into a puzzle
choice, score or learning update.

Two separate sessions of the same AI model each saw one mixed list of 138
items. Each item contained only its number, date, answer length and clue.
The reviewers had no answer key, crossings, article, results, slot ID or
version labels. We merged equal date, length and clue triples before sorting
by their SHA-256 digests. Each of the 22 shared items therefore received
one mark per reviewer, counted in both sets of 80. The other 58 per set
appeared in just one version.

- **R** marks awkward phrasing, grammar or distracting capitals. Ordinary
  crossword fragments are acceptable.
- **S** marks an unclear request or insufficient detail to distinguish plausible
  answers of the given length. Difficulty alone does not count.
- **RS** marks both issues, included once in each of R and S and once in Any.
  A dash in the data marks a clear clue.

Each pair of counts below gives reader A first and reader B second.

| Set | N | R | S | RS | Any | Clear |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Original | 80 | 7/7 | 17/16 | 2/3 | 22/20 | 58/60 |
| Revised | 80 | 4/6 | 15/13 | 2/2 | 17/17 | 63/63 |
| Shared | 22 | 0/0 | 2/2 | 0/0 | 2/2 | 20/20 |
| Original only | 58 | 7/7 | 15/14 | 2/3 | 20/18 | 38/40 |
| Revised only | 58 | 4/6 | 13/11 | 2/2 | 15/15 | 43/43 |
| Distinct items | 138 | 11/13 | 30/27 | 4/5 | 37/35 | 101/103 |

The next table counts how many readers flagged each clue. The last three
columns count matching decisions on readability, specificity and the exact
mark. **132 of 138** distinct items had agreement about whether to raise any
concern. On three of those the readers disagreed on the type of concern.

| Set | N | Neither | One | Both | R agreed | S agreed | Exact |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Original | 80 | 58 | 2 | 20 | 80 | 77 | 77 |
| Revised | 80 | 61 | 4 | 15 | 78 | 76 | 74 |
| Shared | 22 | 20 | 0 | 2 | 22 | 22 | 22 |
| Original only | 58 | 38 | 2 | 18 | 58 | 55 | 55 |
| Revised only | 58 | 41 | 4 | 13 | 56 | 54 | 52 |
| Distinct items | 138 | 99 | 6 | 33 | 136 | 131 | 129 |

These are related judgments from one model. Human enjoyment, actual solving
difficulty and the accuracy of the underlying news require separate evidence.
Crossings might resolve an ambiguity. The same ten practice dates informed the
editorial revisions, so this is a development check. Most answers changed, and
only nine pairs let us compare wording on a fixed fact. The [earlier review](editorial_review.md)
also checked source fidelity and used a different reviewer. Its marks are
excluded here.

## Check the records offline

Run `python -B -m tools.wording_review --check` from the repository root.
The [checker](../../tools/wording_review.py) verifies the mixed list and both
rating files against their original digests. It restores the two ordered clue
sheets, recovers source passages from the dated local editions, compares both
masked and revealed digests for each version, and recalculates the three
tables. It does not call an AI model. The [record](review_marks.json)
preserves each reason, slot, answer, rule, article link and evidence span.
Offsets start at zero and exclude the end position.

For a fresh puzzle replay, run `python -B -m tools.editorial_review`
and repeat with `--reveal` on the corresponding revision. Commit
[727d526](https://github.com/Junaid2-7777/john-crossword/commit/727d526)
contains the original engine and the sheet helper. Use
[b32e5ec](https://github.com/Junaid2-7777/john-crossword/commit/b32e5ec)
for the wording revision. The revised engine
manifest is `ec2017ad0452d830f4ac5da7519a74c58b6d3465f819898f1a3aa3e99304172c`.

| Sheet | Original SHA-256 | Revised SHA-256 |
| --- | --- | --- |
| Masked | `94205c081e8dc0cc796aa1d456140877214659f7328f87237f5d25dfb40bcbf2` | `e07316a4d0c16a254152314ec67292e603b4f8f036898d838bd9af6667b688c4` |
| Revealed | `b5cfc32ef5f9ec0292bf9208d1e6e16728f2e5bd07853a349fc0f41dc5a6e11e` | `42e68061e3c686f9b0a7fb9b759f71a3d938b6d085e0f8b377fa995e7087c429` |

## Try the comparison

Run `python run.py`. Open **Results → Wording → Practice edits**. The slider visits the nine clues with changed text and the same dated answer. Read both versions, then reveal the answer and compare the original notes. Where the two clues used different excerpts, open each to check the surrounding article. Use **Practice first reads** to inspect all 138 distinct prompts. The original and revised sheets each contain 80 entries because both count the same 22 shared prompts.

A separate local request checks the saved reviews against the credited passages. Download **Marks JSON** to keep all entries, including the reviewers’ original notes. The page runs offline without a model. Its ratings were recorded once after play.
