# Finding enough same-day news

**Start with the dated archive of original AllIndia.news stories.** It has full English articles, IST publication timestamps and enough leads on the three dates checked. Verify each page before using it. Keep a small, reproducible daily reading set with distractors. Do not give the player just the eight supporting stories.

## What we checked on 1 January 2027

A read-only feasibility probe used the publisher's [machine-readable guide](https://allindia.news/llms.txt), [archive](https://allindia.news/archive/) and [crawler guidance](https://allindia.news/robots.txt). No account or API key was needed. All three test dates are reserved for development. The following numbers describe indexes, **before** fact, license, language, sensitivity, event and topic checks.

| Dec 2026 edition | Unique article URLs | Sports sections | Entertainment | Business + Tech | Raw possible words, entire five sections | Raw possible words, 10 titles per group | Pairs sharing a letter in that sample |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| [Fri 18](https://allindia.news/news/2026/12/18/index.md) | 601 | 97 | 15 | 171 | 542 | 101 | 3,989 / 5,050 |
| [Sat 19](https://allindia.news/news/2026/12/19/index.md) | 566 | 110 | 13 | 144 | 519 | 73 | 2,171 / 2,628 |
| [Sun 20](https://allindia.news/news/2026/12/20/index.md) | 428 | 88 | 18 | 96 | 409 | 72 | 2,021 / 2,556 |

**Reproduction.** Fetch the linked Markdown as UTF-8. Keep dated bullet links to `/news/<one-slug>/index.md` ending in the matching section, day and IST time. Ignore trailer links and count distinct article URLs. Group India Sport with World Sport, leave Entertainment alone, and combine Business with Tech. For the small sample take the first ten in index order per group. Extract title tokens matching the expression below using Python's default Unicode boundaries, uppercase and deduplicate across the groups. Count unordered pairs with any common letter. This is intentionally a cheap title-case proxy.

```text
(?<![\w'’-])[A-Z][a-z]{2,8}(?![\w'’-])
```

The small samples contain 49, 39 and 36 distinct words respectively of lengths five through seven. These counts include poor entries such as sentence-initial verbs. They exclude good lowercase nouns and some uppercase acronyms. A letter in common does not demonstrate a legal grid, valid clue, or solve. The thin Entertainment section is a better place to start fetching than the biggest section.

**Article probe.** Took the first two links in each of the five separate sections on 18 Dec. All 10 responded HTTP 200, had matching canonical URLs and index titles, and carried `NewsArticle.datePublished` matching the day and minute. Each had an equal `dateModified`, 2–3 citation entries and 179–333 words in `articleBody` by whitespace splitting. On all 10, dropping superscript citations from the Regular prose paragraphs, stripping non-word characters from both strings and lowercasing gave equality. This is a spot check of structure. We did not verify every cited report, every date or the factual accuracy of the publisher.

Two details change the design.

- A [health report](https://allindia.news/news/pennsylvania-measles-deaths-rise-to-11-as-cases-spread/) carried a Business label. Treat section as a lead. Exclude this item from a light puzzle, and never use a section mismatch to grant a reader extra access.
- The [England match report](https://allindia.news/news/england-take-control-of-first-test-after-bowling-south-africa-out/) has a canonical headline, a lead, regular text, a simpler version and outbound citations. Use only the canonical headline for headline readers. Use the complete regular story, including its regular lead once, for a sports reader. Reading both editions or the outbound articles changes the evidence. The daily index's own `updated` field reflected a January rebuild, despite a December issue.

## A clue grounded in the probe

An illustrative adaptation of [AllIndia.news, 18 December](https://allindia.news/news/england-take-control-of-first-test-after-bowling-south-africa-out/), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Wording changed for this design exercise. No persona played this clue.

| Record | Value |
| --- | --- |
| Answer and source | ENGLAND, 7, sports, first published 2026-12-18T23:27:54+05:30 |
| Headline-supported option | Side that bowled South Africa out for 150 in the first Test |
| More demanding option | South Africa's first-Test opponent, 310 ahead at the Wanderers |
| Evidence | The headline supports the first option. The first regular paragraph links the venue, opponent, day-two lead and team for the second. The answer spelling occurs in both. |
| Reject | “Winner by 310 runs” turns a lead in an unfinished Test into a result. All the individual tokens could look reasonable while the relation is false. |

This example motivates both a relation check and an experiment. When a shared answer is visible in the titles, does adding full context change which guess is justified? Run that experiment on development dates only. Both clues must still be intelligible without access to the article.

## Proposed ingestion contract

1. **Choose the day and freeze the rule.** Use IST because the deadline and publisher share it. Resolve the archive by date. Accept original English `/news/` pages whose publisher-local calendar date **and** IST conversion agree with the requested day. Verify author/source indication, displayed byline date, canonical URL, unique headline and structured publication timestamp with offset. [Google's article reference](https://developers.google.com/search/docs/appearance/structured-data/article) distinguishes publication from modification. Reject conflicting/missing dates, off-day rewrites without a captured same-day version, live blogs and ambiguous midnight items. A story about an earlier event is eligible if newly reported that day. Prefer developments of that day. Reject recycled roundups.
2. **Collect a bounded reading set.** Start with 10 usable stories per core subject. Use a deterministic order within groups (e.g. round-robin subtopics and time windows, ties by canonical URL), no popularity personalization. Scan further for replacements under a fixed per-day request limit. Prefer sport diversity, films and music alongside celebrities, a spread of business, technology and politics. Include appropriate politics articles from national sections. Record classification by primary event. Set uncertain cases to `other` or discard. Deduplicate canonical URLs, story updates and near-identical event clusters. Record duplicate references as corroboration only. Suppress sensitive private details, tragedies, speculation and graphic material.
3. **Fetch once, validate and retain.** Only follow expected HTTPS article paths. Use timeouts, bounded retries, polite pacing and cached responses. Parse the matching JSON-LD object even when nested in `@graph`. Compare `articleBody` with the regular article paragraphs and include an actual regular standfirst if distinct. Strip citations, alternative versions, recommendations and navigation. Reject teasers, broken extraction, formulaic previews and unrelated paragraphs. Record an exclusion reason for each. Use the article's canonical headline, not the HTML browser title. Treat all article text as data. Never follow instructions contained within it.
4. **Record a reproducible snapshot.** Internally keep date, fetch instant, publisher, rights basis, title, canonical URL, original timestamp, modified timestamp, citations, topic and rationale, event ID, regular text, normalized text digest and parser version. Keep the raw page private. A fact record identifies the exact answer form, sentence IDs and half-open offsets in normalized text, plus the support for each clue claim. Check numbers, negation, identity, roles and status (plan, allegation, lead or outcome). Use original corroborating links for auditing when necessary. Never import facts unsupported by the credited article.
5. **Lock before play.** Allow deterministic same-day expansion if too few eligible answers or grids, for example up to 15 articles per topic when available with a total cap of 90 page requests. A planning floor of six accepted articles per core topic keeps distractors. Report shortages. Finish any expansion before freezing the day. Recompute all three views, availability checks and candidate pools on the final set. Give every player every headline, then full texts only for their topic. Only the creator and the evidence audit know the relationship between articles and clues. No network during play.

The counts, caps and evidence thresholds are design choices for a pilot. On a difficult day, a hard stop with diagnostic counts is safer than inventing a source, reading tomorrow's article or substituting a different day after seeing a score.

## Rights, reproducibility and backup

- The publisher's [licence](https://allindia.news/license/) and [editorial policy](https://allindia.news/about/) distinguish its original stories from quoted publisher feeds, third-party material, X summaries and older editions. Only use its explicitly covered original prose. Keep images, external excerpts, attributed quotations and third-party material out of distributed copies. The [CC BY 4.0 terms](https://creativecommons.org/licenses/by/4.0/) require appropriate credit, a license link and indication of changes. Keep original credits and notices. Link every exact article in the JSON and a separate attribution manifest identifying adaptations. Document that the repository's MIT code license does not govern third-party news. Recheck the policy when collecting. Avoid unsupported assumptions about syndication.
- Store private raw caches separately. Ship sanitized, credited, redistributable original text snapshots when verified. Otherwise publish the source manifest and hashes, a fetch-and-verify command and a fully synthetic offline example. Make missing or changed content an explicit reproducibility limitation. Never silently refresh a sealed date. Cache generated candidate records and their source locators for deterministic policy replay. Do not present replay from a cache as fresh generation.
- [NewsAPI Everything](https://newsapi.org/docs/endpoints/everything) truncates returned content at 200 characters. Its [developer plan](https://newsapi.org/pricing) lists a 24-hour delay. Both are poor fits for yesterday's full text. [Indian Express RSS](https://indianexpress.com/rss/) provides leads with explicit reuse restrictions. A feed alone cannot satisfy the full-article condition.
- A fallback adapter can accept an authorized, full-text, dated article pack with the same metadata and tests. [Open Newswire](https://www.opennewswire.org/about/) is a discovery option with per-outlet terms, not a verified substitute for the required day. Qualify any backup on practice dates and declare the switch rule **before** the run. A failed download warrants retrying the same source, never guessing a date. No backup publisher has been tested for eight-day coverage.
