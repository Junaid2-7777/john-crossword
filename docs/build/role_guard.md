# Keeping job titles accurate in clues

A report can call someone a coach while describing a departure. A clue that
retains only the club and job can make that person sound like the incumbent.
The [role writer](../../creator/patterns.py) keeps the qualification with the
person and drops the reverse clue when it would imply a current appointment.

## Examples from the development editions

These generated clues adapt the linked AllIndia.news articles under
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The examples come
from the isolated comparison below at [the wording revision](https://github.com/Junaid2-7777/john-crossword/commit/b32e5ec).
Additional writers can offer other clues.

| December 2026 | Answer and source | Selected clue |
| --- | --- | --- |
| 11 | [AMRAN](https://allindia.news/news/indonesias-parliament-picks-amran-sulaiman-as-vice-president/) | Sulaiman chosen as vice president by Indonesia's parliament |
| 12 | [BART](https://allindia.news/news/belgian-pm-bart-de-wever-resigns-after-budget-talks-fail/) | Before De Wever in the outgoing Belgian PM's name |
| 13 | [BRIAN](https://allindia.news/news/brian-kelly-named-western-michigan-head-coach-on-five-year-deal/) | Before Kelly in the former LSU and Notre Dame coach's name |
| 15 | [SMITH](https://allindia.news/news/miami-dolphins-weigh-jeremiah-smith-or-drew-mestemaker-in-2027-draft/) | Ohio State wide receiver Jeremiah |
| 16 | [HARSH](https://allindia.news/news/television-actor-harsh-rajput-marries-kanishka-maheshwari-in-red-wedding-outfits/) | Before Rajput in the television actor's name |
| 17 | [ALLEYNE](https://allindia.news/news/gloucestershire-head-coach-mark-alleyne-leaves-club-by-agreement/) | Departing Gloucestershire head coach Mark |
| 17 | [BANSAL](https://allindia.news/news/vikas-bansal-leaves-amazon-pay-india-ceo-role/) | Former Amazon Pay India CEO Vikas |
| 19 | [CREMER](https://allindia.news/news/zimbabwe-spinner-graeme-cremer-ends-playing-career-at-40/) | Former Zimbabwe captain Graeme |

## Evidence and limits

- The writer reads the words adjacent to each name. An explicit departure
  requires a matching construction such as leaving a company or stepping down.
  A reported resignation can precede the end of caretaker duties, so the clue
  can say “outgoing”. A completed exit can support “former”. A selection for
  another post can supply the appointment itself without asserting a start date.
- A second mention can veto a bare job title only for the same printed name,
  organisation and job. CEO, PM and CM can match their expanded titles.
  The supporting sentence still has to supply the clue. A departure headline
  alone cannot add “former” to a different sentence.
- Leaving a city or a playing field, a colleague leaving and a batter retiring
  hurt all fail the job-change test. For player retirement the writer looks for
  an explicit career ending. A coach can end a playing career and keep coaching.
- Compound titles retain the institution or sport when the wording supports it.
  A leading medium such as “Television” becomes lowercase inside the clue.
  An explicit foreign country in the headline can make “region” safer than
  “state” for a place that shares its name with an Indian state.
- This is a small English grammar. Pronouns, nicknames, indirect announcements,
  ambiguous team departures and unstated effective dates can still require
  editorial review. The writer does not infer a person's current office from
  other articles or later editions.

## Isolated review on 1 January 2027

The comparison used the stored banks at `1f09a9d` and the same ten development
editions with their saved syntax. To isolate this edit, the other writers,
including the sports result and film sections of the same file, came from
that revision. Each `bank.compile_bank` result passed `bank.verify` in memory.
No data files were written and no puzzles were played.

| December | Role variants before | After | Reworded answers |
| --- | ---: | ---: | --- |
| 11 | 34 | 34 | AMRAN, SULAIMAN |
| 12 | 33 | 33 | BART, WEVER |
| 13 | 30 | 29 | BRIAN, GOYAL, KELLY. COACH dropped |
| 14 | 22 | 22 | BAILEY |
| 15 | 31 | 31 | DHONI, GOYAL, JEREMIAH, SMITH |
| 16 | 32 | 32 | HARSH, RAJPUT |
| 17 | 37 | 37 | ALLEYNE, BANSAL, GOYAL, MARK, PUNJAB, VIKAS |
| 18 | 34 | 34 | None |
| 19 | 22 | 22 | CREMER |
| 20 | 16 | 16 | None |
| **Total** | **291** | **290** | **21 rewrites and one removal** |

The comparison grouped variants by edition, answer, article ID, cue, rule and
clue. The six rules were `role_name`, `apposition`, `coach_job`, `company_role`,
`state_office` and `national_office`. The revised appointment clues on 11 December
also displaced two direct headline gaps. Across all rules, dated answer rows
went from 1,629 to 1,628 and variants went from 1,936 to 1,933.

Run the [synthetic checks](../../tests/test_role_guard.py) with
`python -B -m unittest tests.test_patterns tests.test_role_guard`.
