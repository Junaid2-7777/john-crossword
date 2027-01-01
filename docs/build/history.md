# Can CommonsWire supply 50 more crossword dates?

**No.** The strict timestamp screen leaves 18,690 distinct stories across
5,848 IST dates. The busiest date has 21 stories. No date in this set has
eight events with supported answers across all three specialist topics. Keep
CommonsWire out of the five-round learning run and any claim of cross-date
improvement.

## How many dates survive?

The **target** requires 25 distinct events, with at least eight supplying
different shortlisted answers and at least two such events in each of sports,
entertainment and current affairs. The **floor** requires eight events with
different shortlisted answers and at least one such event per core topic,
with no 25-story minimum. Both count each IST date once.

| Cumulative screen | Events | Dates | ≥25 events | ≥25 and ≥2 stories per topic | Target | Floor | Grids at target / floor |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| As dated, including short posts | 135,431 | 8,122 | 1,998 | 315 | 72 | 355 | 62 / 279 |
| Full length | 72,827 | 8,084 | 224 | 24 | 4 | 57 | 4 / 40 |
| Known clock | 52,957 | 7,975 | 21 | 0 | 0 | 2 | 0 / 2 |
| Same IST | 37,553 | 7,184 | 12 | 0 | 0 | 1 | 0 / 1 |
| Strict time | 18,690 | 5,848 | 0 | 0 | 0 | 0 | 0 / 0 |
| Editorial | 1,777 | 1,412 | 0 | 0 | 0 | 0 | 0 / 0 |

Even before enforcing precise clocks, **only 24 full-length dates meet
the story and topic counts**. All 224 dates with at least 25 stories have
two current affairs stories, 96 have two sports stories and 58 have two
entertainment stories. Seven of the 24 meet the answer floor. Four meet
the full target. The full-length floor dates span 6 January 2006 to
29 October 2012. Only 4 April 2007 survives through the same-IST screen.
Its 21 stories include one sports story. Eight events supply 12 distinct
shortlisted answers.
At strict time, 24 dates still have eight stories with all core topics
present, but none has eight events with eligible answers.

The [creator shortlist](../../creator/terms.py) checks 3–9 letter spans in
both headline and body, applies its editorial rules and selects up to two
distinct terms per event across up to 48 events per topic. The full-length
screen has 60 days meeting the floor before enforcing distinct shortlisted
answers and 57 after. A different matching algorithm could recover some
of those three days. It cannot repair the shortfall in story counts.

Grid counts are dates with a connected eight-word 9×9 layout from eight
events. The target requires at least two entries per topic and the floor
requires one. The [constructor](../../creator/layout.py) used seed 0, a 2,000-node budget per
date per screen, and a limit of 16 layouts for target pools or one otherwise.
All entries received the same zero-merit placeholder cue in memory. The
search exhausted its budget without a result on 17 full-length floor dates.
Failure does not prove impossibility. A layout demonstrates geometry only.
There was no clue writing, fact checking or play.

## Scope

This follows the [metadata study](../research/scale.md). Obada Kraishan's
[CommonsWire v0.3.0](https://huggingface.co/datasets/obadakr/commonswire/blob/v0.3.0/README.md)
reports 157,673 English rows across three licence classes. The [paper](https://arxiv.org/abs/2612.05772)
describes how the corpus handles permissions and corrections. We read all six
CC BY files from [the pinned release](https://huggingface.co/datasets/obadakr/commonswire/tree/6c8ccecb9c524e0fc012e9beab03a60774bae405/data/by).
Of 291,909 rows, 152,954 had the publisher or edition language tag `en` on
8,231 IST dates. There was no independent language identification. We left
out CC BY-SA and public-domain files to limit this study to attribution-only
licences. The release ends on 24 November 2026. The audit rejects any
English record past 30 November IST.

## What counts as one day

The screens are cumulative. We first use the recorded publication time
converted to IST. We then require 65–1,600 body words and headlines of
12–180 characters, close to the [reading edition](../../news/edition.py). This
removes 59,629 short items, 3,475 long ones and 63 remaining titles.

- **Known clock** removes two publishers with date-only inputs. The
  [English Wikinews dump parser](https://github.com/obadaKraishan/commonswire/blob/17f35317286c72eb87f8f2ffcdff68b46276adc3/src/commonswire/wikidump.py#L271-L275)
  inserts noon UTC. The [Africa Is a Country parser](https://github.com/obadaKraishan/commonswire/blob/17f35317286c72eb87f8f2ffcdff68b46276adc3/src/commonswire/fetchers/pages.py#L268-L277)
  inserts midnight UTC. Neither establishes an IST publication instant.
- **Same IST** checks the order of publication, any recorded edit and retrieval.
  It rejects edits on other IST dates but allows an absent edit time. A
  [WordPress post](https://github.com/obadaKraishan/commonswire/blob/17f35317286c72eb87f8f2ffcdff68b46276adc3/src/commonswire/fetchers/wordpress.py#L257-L269)
  can have no recorded edit time if its last change preceded publication.
- **Strict time** also requires a recorded edit time and the same calendar
  date in UTC and IST for both publication and edit. This intentionally
  sacrifices some valid evening UTC stories to avoid ambiguous dating.
- **Editorial** then applies quote, embedded-content, contact and sensitivity
  screens. These approximate the regular edition. Individual article pages,
  original versions and external corroboration remain unverified.

The highest unfiltered English source count was 567 SciDev.Net records on
24 April 2003 IST. As many as 47 claimed the same publication second. That
concentration warrants caution about archive timestamps. We did not infer
the underlying publication dates or move any records between dates.

## Rights, changes and duplicate reports

The [release terms](https://huggingface.co/datasets/obadakr/commonswire/blob/v0.3.0/LICENSES.md)
apply per article. We matched each publisher to the expected host, licence
version and licence URL using the [source registry](https://huggingface.co/datasets/obadakr/commonswire/blob/v0.3.0/sources.csv).
The credit line had to contain the title, source URL, licence version and all
listed author and translator names.
We required a byline except for [Wikinews](https://en.wikinews.org/wiki/Wikinews:Copyright).
The other publishers were [Global Voices](https://globalvoices.org/about/global-voices-attribution-policy/),
[SciDev.Net](https://www.scidev.net/global/content/media.html),
[Balkan Diskurs](https://balkandiskurs.com/en/republishing-guidelines/),
[Africa Is a Country](https://africasacountry.com/about) and
[360info](https://360info.org/about-us/disclaimer-and-copyright/).
Any later reuse of text needs the original credit, licence link, disclosure
of changes and review of publisher-specific conditions. This study exports
counts and dates only.

The [change ledger through 0.3.5](https://huggingface.co/datasets/obadakr/commonswire/blob/5577645b32bf0db330f7450da4d9bb308e21acca/changes.csv)
listed 63 withdrawals, all absent from the English CC BY rows, and 48
post-release edit records. Ten English CC BY rows matched later edits.
The [takedown register](https://github.com/obadaKraishan/commonswire/blob/main/data/takedowns.csv)
was empty. Only [ID and change metadata](https://github.com/obadaKraishan/commonswire/blob/17f35317286c72eb87f8f2ffcdff68b46276adc3/src/commonswire/changes.py#L1-L17)
were used from newer versions.

We removed those ten rows, 12 more rows with a status other than `live`,
16,399 fact-checks, 179 rows failing the origin or credit check and 22
rows flagged as near duplicates. We verified [NFC body hashes](https://github.com/obadaKraishan/commonswire/blob/17f35317286c72eb87f8f2ffcdff68b46276adc3/src/commonswire/schema.py#L86-L88)
and found no further repeated IDs or identical bodies among the remaining
136,332 rows. We applied [topic classification](../../news/topics.py) once per
story and repeated event deduplication per day after each screen. No source gets a
desk bonus. CommonsWire supplies link hosts without a full list of source
citations, so we passed no citation URLs. The lexical event match can miss
duplicates or merge related reports. The classifier can also misread topics.

## Reproduction

From the repository root, run `python -m tools.history_audit --fetch` in
an environment with PyArrow. This optional check used Python 3.14.7 and
PyArrow 26.0.0. Windows may need the `tzdata` package. The
[audit](../../tools/history_audit.py) downloads about 641 MB, verifies file
digests and processes batches of 128 rows with one worker. The command
removes its temporary download directory under `.work/history` when it exits.
For repeated local checks in this study, we read the same verified files
directly from the ignored `.work/history` cache using `audit(WORK)`.
It refreshes the change ledger and takedown register, so later corrections
can change the [counts](history_counts.json). It never visits article URLs,
trains a model, calls the players or creates a news pack.

## Build log · 1 January 2027 IST

- 05:38–05:42. Checked the release range, source register, publisher terms,
  timestamp handling and removal records. Verified all six Parquet digests.
- 05:45. Completed the first English pass. The strict timestamp check put
  even the busiest day below 25 events.
- 05:47. Separated date-only sources, absent edit times and actual date
  conflicts. Confirmed the four full-length target dates each supply a grid
  with at least two entries per topic when time checks are relaxed.
- 05:50. Repeated the audit including author and translator checks. Reproduced
  the counts and independently checked the sole same-IST floor date.
- 05:52. Repeated the full run after the engine switched to more precise
  weighted sums during event matching. All counts were unchanged.
- 05:54. Reran with the edition's stricter quotation and contact filters.
  The final screen kept 1,777 events, at most five on any date. All earlier
  screens were unchanged. Checked source hashes, date boundaries, credit
  requirements, report totals and local links. Ruff passed.
