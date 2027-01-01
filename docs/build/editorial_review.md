# Editorial review of ten practice puzzles

**59 of 80 clues read clearly and gave a specific pointer on the first pass.**
The most common concern was a clue that identifies the story but leaves the
reader guessing which participant to name. All 80 answer spellings were present
in the cited passages. Three role clues lost a qualification about when someone
held a job.

This was a two-pass **AI editorial review** of the 11–20 December 2026 practice
puzzles at `ac8f1d7`. No human playtest was conducted. The reviewer had worked
on some clue writers and seen some practice material before. Masking the answer
sheet reduced hindsight bias but could not undo that exposure. These judgments
are separate from the learning experiment. They did not change any generator,
bank, selection, play, update or first-pass mark in this review.

## What the reviewer saw

Each of two independent runs of [five rounds](../../engine/formal.py) used the
full local news and clue banks, layout seed 0, selection seed 0, no layout
subsampling and in-process play. Each run started from `policy.initial_state()`
on its first day, 11 or 16 December. Within each run the next choice used the
updated state from the previous day's adaptive plays. The review took all eight
adaptive clues on all ten dates, in order. It excluded the comparison boards.
There was no selection by result.

Before revealing any key, the reviewer saw just the date, slot ID, answer length
and clue. The grid, letters, sources, topics, rule names and scores were hidden.
Each clue got two independent checks.

- **R for readability.** Flag an awkward or broken phrase, misleading grammar,
  orphaned fragment or distracting capitalisation. Conventional crossword
  fragments and compact headline grammar are acceptable.
- **S for specificity.** Flag an unclear request, a missing distinguishing detail
  or several plausible fills of the given length. A less familiar name or a
  difficult subject does not suffice. These are judgments about the clue on
  its own. Crossings can resolve some of the uncertainty.

The reviewer recorded reasons and froze all 80 marks before opening the solution
sheet. The second pass compared every answer and assertion with the selected
title or body span, checking names, roles, scope, timing, quantities and
potentially insensitive phrasing. It also checked the corresponding heading or
opening text and read further into questionable cases. This measures fidelity
to the local reports. It does not establish that a publisher's account is true.

## First pass

There were **7 R flags and 18 S flags**. Four slots had both, giving 21 distinct
flagged clues. The first column of counts excludes both kinds of flag. A dash
means no flags in that category. IDs use the puzzle's across and down numbering.

| December | Clear out of 8 | R slots | S slots |
| --- | ---: | --- | --- |
| 11 | 5 | 3D | 2D, 3D, 8A |
| 12 | 8 | — | — |
| 13 | 7 | — | 6A |
| 14 | 5 | 5A | 4D, 5A, 6A |
| 15 | 5 | 4A | 2D, 3D |
| 16 | 5 | 2A, 6D | 3D, 6D |
| 17 | 7 | — | 7A |
| 18 | 6 | 3A | 3A, 4D |
| 19 | 7 | — | 7A |
| 20 | 4 | 2D | 1D, 3A, 6A |

### Where readers may struggle

The examples below quote or adapt AllIndia.news reports under
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Links identify
the source of each example. The replay prints article IDs and exact offsets.

| Day and slot | Clue and answer | Editorial judgment |
| --- | --- | --- |
| 11 · 2D | “___ says IPL 2027 auction key for Malik and Unadkat” · [CHOPRA](https://allindia.news/news/chopra-says-ipl-2027-auction-key-for-malik-and-unadkat/) | The two players anchor the subject. Nothing identifies the speaker as former batter Aakash Chopra. |
| 11 · 3D | “Hammer who leads the way in Mumbai morning track work” · [MIDNIGHT](https://allindia.news/news/midnight-hammer-leads-the-way-in-mumbai-morning-track-work/) | Midnight Hammer is a horse. “Hammer who” reads like a person's surname and gives little indication that the first word of a racing name is wanted. |
| 14 · 6A | “Side that beat Bournemouth 4-1” · [ARSENAL](https://allindia.news/news/odegaard-double-helps-arsenal-go-six-points-clear/) | Several seven-letter clubs are plausible before consulting the news. The passage also identifies the Emirates Stadium and two goals by Odegaard. |
| 15 · 4A | “Group proposing higher Rs 50 lakh limit for wilful default Label (abbr.)” · [RBI](https://allindia.news/news/rbi-proposes-higher-rs-50-lakh-limit-for-wilful-default-label/) | The change is correctly presented as a proposal. The noun stack and isolated capital on “Label” make it hard to read. |
| 18 · 3A | “Title with Part One for rent on JioHotstar” · [RAMAYANA](https://allindia.news/news/ramayana-and-call-me-bae-season-2-lead-new-ott-releases/) | The service and rental model are supported. “Part One” is part of the actual title, but the clue offers little else to identify the work. |
| 20 · 6A | “Cunha hopes ___ match can turn Manchester United's season” · [ARSENAL](https://allindia.news/news/cunha-hopes-arsenal-match-can-turn-manchester-uniteds-season/) | The gap could take a match type or an opponent. This is the same answer as 14 December 6A, from a different report. |

All four `sports_result` clues drew an S flag. The other three were Goa against
Delhi, Bengal against Karnataka and France against India in squash. A precise
score can still be hard to attach to a fixture without its competition or stage.
Eight of the 18 gap clues and ten of the 62 other clues drew S flags. These are
small descriptive counts. The stories and answers differ across the two groups.

## Evidence pass

The selected passages came from **30 headlines and 50 body excerpts**. In all 80
the answer was a whole word, the article date matched the puzzle and the excerpt
matched the stored offsets. No answer was reversed with its opponent or linked
to an unrelated individual. The reviewer saw no clue that exploited a personal
tragedy or repeated a sensitive allegation.

### Three roles where the timing matters

These names and roles have textual support. The clues can leave an inaccurate
impression of who still holds the position. The latter two read smoothly enough
to pass both initial checks. All three used `role_name`.

| Day and slot | Printed clue and answer | What the cited passage says |
| --- | --- | --- |
| 13 · 6A | “Before Kelly in the Notre Dame coach's name” · [BRIAN](https://allindia.news/news/brian-kelly-named-western-michigan-head-coach-on-five-year-deal/) | `39ef85a4f70993ab` calls him a **former** LSU and Notre Dame coach hired by Western Michigan. |
| 17 · 5A | “Amazon Pay India chief executive officer Vikas” · [BANSAL](https://allindia.news/news/vikas-bansal-leaves-amazon-pay-india-ceo-role/) | `aa4337e937d1c8cb` says he **has left** the company. |
| 17 · 6D | “Gloucestershire head coach Mark” · [ALLEYNE](https://allindia.news/news/gloucestershire-head-coach-mark-alleyne-leaves-club-by-agreement/) | `816241a65d72364d` reports his departure by agreement. |

### Three narrower caveats

- **11 December 4D, [SENSEX](https://allindia.news/news/sensex-and-nifty-open-lower-as-us-inflation-worries-hit-markets/).**
  “Index down 292 points to 83,547.40” matches the News24 figures in
  `f0651af64d7bb3bd`. The first-pass note called it a closing level. The report
  describes early trading and attributes a different fall to another outlet.
  The clue itself never calls this a close.
- **15 December 2D, [TELANGANA](https://allindia.news/news/telangana-to-press-for-half-of-godavari-cauvery-link-water/).**
  “___ to press for half of Godavari-Cauvery link water” reproduces the headline
  of `2d5a727a365e5ffb`. The body limits the request to the first phase.
- **19 December 7A, [HONASA](https://allindia.news/news/ather-and-honasa-lead-3-2-bn-rise-in-new-age-tech/).**
  “Ather and ___ lead $3.2 Bn rise in new-age tech market value” follows
  `4f5d96c19e2532eb`. That is the rise across 74 stocks. The body says Ather
  and Honasa touched new highs and names Wakefit as the biggest percentage
  gainer. “Lead” does not establish a ranking by return.

## Enjoyment and variety

The most satisfying clues offered two ways into a fact. On 16 December 7A,
“Microsoft cloud service in IndiGo's outage update” points to
[AZURE](https://allindia.news/news/indigo-flights-return-to-normal-after-azure-outage-cancelled-hundreds/)
through the vendor and the news event. On 20 December 7A, “City of the BRICS
handover from India to China” gives
[JAIPUR](https://allindia.news/news/india-passes-brics-leadership-to-china-after-jaipur-meeting/)
a specific diplomatic occasion. On 12 December 1D, the Doom cutout in Hyderabad
makes [DOCTOR](https://allindia.news/news/fans-install-100-foot-doctor-doom-cutout-near-hyderabad-hitex/)
a natural completion even without specialist knowledge.

Across ten boards there were **70 distinct answers and 78 distinct clue texts**.
Twenty-one slots used `role_name`. Six supplied initials directly, and four
asked for RUNS from a victory margin. These offer quick starts but reward the
same move repeatedly. The Karnataka chief minister clue recurred on consecutive
days, 14 and 15 December, and the Pakistan Super League initials recurred on
17 and 19 December. Enjoyment is the reviewer's qualitative impression. Neither
a solve rate nor a human preference was measured.

## Reproduce the sheets

From the repository root, run the [offline helper](../../tools/editorial_review.py)
first without answers. Save your judgments before running it again with
`--reveal`. The helper reads only the ten practice dates and prints UTF-8 text.
No checkpoints, readings or clue banks are written.

```text
python -B -m tools.editorial_review
python -B -m tools.editorial_review --reveal
python -B -m unittest tests.test_editorial_review
```

The first line is the SHA-256 digest of the ordered records, calculated before
formatting. The revealed records include the selection and bank identifiers.
Offsets are zero-based with the end excluded. The review ran on Python 3.11.17.
Both sheets were reproduced exactly with the helper. The three synthetic tests
also passed on Python 3.14.7.

| Original sheet | Record digest |
| --- | --- |
| Masked | `94205c081e8dc0cc796aa1d456140877214659f7328f87237f5d25dfb40bcbf2` |
| Revealed | `b5cfc32ef5f9ec0292bf9208d1e6e16728f2e5bd07853a349fc0f41dc5a6e11e` |

If code or data change, check both digests before comparing a replay to the
slot judgments above. The helper accompanies this report and can be run with
the engine and practice banks from the reviewed revision.
