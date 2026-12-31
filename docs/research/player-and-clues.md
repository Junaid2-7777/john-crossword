# Playing blind and writing fair clues

**Recommendation.** Freeze one retrieval player. Give each persona the same crossword and a different reading of the same day. Keep the answer key in the referee. Vary the facts and the support a clue gives, and observe what each reader can actually do. The five-to-six goal belongs to the creator alone.

Start with [the player contract](#reading-and-playing) or [a worked example](#a-fictional-example-from-source-to-guess). This document proposes a design. The only scores calculated here use invented text.

## What the research changes

### Solving and human behavior

| Source | Evidence | Design consequence |
| --- | --- | --- |
| [Thanasuan & Mueller, 2014](https://www.frontiersin.org/journals/psychology/articles/10.3389/fpsyg.2014.01018/full) | Compared models with expert and novice solvers. Retrieving meanings and using partial letter patterns both mattered. | A credible player can defer a shaky clue and revisit its candidates after solving a neighbor. This does not validate any particular confidence rule. |
| [Ginsberg, Dr.Fill](https://arxiv.org/abs/1401.4597) | Weighted constraint search combines answer preferences with hard crossing constraints and uses heuristics for which slot and answer to try. | Treat length and confirmed letters as hard constraints. Rank uncertain choices separately. Full-grid backtracking would obscure the sequence of real guesses here. |
| [Wallace et al., ACL 2022](https://aclanthology.org/2022.acl-long.219/), [team walkthrough](https://bair.berkeley.edu/blog/2022/05/20/crosswords/), [Berkeley solver code](https://github.com/albertkx/Berkeley-Crossword-Solver) | A neural clue retriever proposes answers, then messages between intersecting entries and local search resolve conflicts. The repository describes pretrained indexes and GPU-based solving. | Separate retrieval from grid reasoning. Reuse the idea at small scale. Historical answer embeddings offer little control over what each reader was allowed to see. |
| [Saha et al., NAACL 2025, §5.1 and limitations](https://aclanthology.org/2025.naacl-long.104.pdf), [LMCrossword](https://github.com/espressoVi/LMCrossword) | On 100 sampled Monday NYT puzzles, SweepClip with GPT-4 Turbo reached 93.1% character accuracy, 89.6% exact clue accuracy and 48% error-free puzzles. The authors discuss length errors and inference cost. | Measure whole entries solved and enforce lengths outside a language model. These figures offer no forecast for short news puzzles or the three personas. |
| [Kulshreshtha et al., Down and Across, ACL 2022](https://aclanthology.org/2022.acl-long.189/) | Around 9,000 NYT puzzles and more than half a million distinct clue–answer pairs span factual, abbreviation, fill-in and wordplay styles. | Borrow the distinction between clue-level QA and whole-puzzle testing. Existing clue banks do not satisfy same-day provenance and are unnecessary to run this design. |
| [Iaquinta et al., CLiC-it 2025, §4](https://aclanthology.org/2025.clicit-1.50.pdf) | Sixty Italian speakers each saw 40 of 160 clues with length and initial letter supplied. The authors report associations between model surprisal and human success that vary by clue type. | Language-model likelihood conditional on a known answer could be a research feature for the creator. It would expose the solution to the player. The study does not calibrate English news difficulty. |

### News, evidence and clue writing

- **Closest precedent.** [Majima & Ishihara, CIKM 2023, Fig. 1 and §5](https://arxiv.org/pdf/2308.04688) use Japanese news, entity detection, masked context and supplementary vocabulary. They explicitly flag ambiguous blanks, unsuitable nouns and faithfulness risks. Borrow evidence extraction. Require a same-day article for every entry. A blanked headline is a useful baseline, but eight of them make a copying exercise.
- **Separate the reader's view from the full story.** [NewsQA, §3](https://aclanthology.org/W17-2623.pdf) separated people asking questions from article readers selecting spans. The question writers saw a headline **and summaries**. Here the non-specialist gets the headline alone. [Chen et al., DrQA](https://aclanthology.org/P17-1171/) separate retrieval and span selection. [Rajpurkar et al., 2018](https://aclanthology.org/P18-2124/) show why extractive readers need a way to abstain in the presence of plausible distractors. A weak or unsupported best span can yield an empty guess, which still costs a miss.
- **Draft alternatives, then filter.** [Zugarini et al., Clue-Instruct, 2024](https://aclanthology.org/2024.lrec-main.297.pdf) pair 44,075 contexts and keywords with three clues each. In the human assessment of 1,800 clues only about 72% earned the top grade. The rubric distinguishes generic wording, false claims and answer leaks. Their Wikipedia-based educational dataset is a process reference. It supplies no evidence about today's stories.
- **Give the reader a type.** [Berruti et al., BEA 2024, §§3–4](https://aclanthology.org/2024.bea-1.31.pdf) discuss how to replace vague descriptions with entity categories and annotate grammar separately from correctness. A source-supported cue such as “goalkeeper” helps a human distinguish two names. An incorrect role can make an otherwise fluent clue impossible.
- **Read like an editor.** [Patrick Merrell's constructor guide](https://amuselabs.com/resources/guides/writing-crossword-clues/) covers grammatical substitution, signaling short forms and avoiding answer repetition across the grid. [News Games' mini](https://www.newsgames.org/newscrossword) demonstrates the product idea of showing related articles after play. Its page describes several news-linked clues. This project needs all eight. Marketing claims about engagement provide no evidence of difficulty.

## Reading and playing

### What crosses each boundary

1. Take the complete deduplicated day accepted by ingestion **before** answer selection. Assign one topic to each story using a fixed rule. Classify by what the article is about. A sportswear company's quarterly earnings can be business even if an athlete is quoted. When classification is unclear, use `other` and expose just the headline. Never reclassify a story to improve a score.
2. Materialize three views. Everyone gets every title, including stories that contribute no answer. Add the complete article text for sports to the sports fan, entertainment to the entertainment fan and politics, business and tech to the current affairs fan. If only a teaser is available, the full-article requirement is unresolved. Replace the source or decline it before constructing the puzzle. Remove unrelated page furniture, recommendations and embedded headlines from other days.
3. Serialize only those visible strings in a stable order independent of which stories were used. Build each search index, including its document frequencies, **after** filtering. A joint index masked at display time can still let invisible words affect ranking. Remove URLs, summaries, tags, thumbnails, source-to-clue mappings, selected flags, creator scores, candidate lists and all cross-persona data. A word in the allowed news is legitimate evidence. A labeled answer, or a title pre-attached to its clue, would leak the key.
4. Create one public board with a block/open mask and ordered slots containing ID, coordinates, direction, length and clue only. Verify identical board bytes for all three runs. Launch a fresh player process per persona, with a clean working directory, only its projected input and fixed dependencies, no tools for web or file lookup and no previous state. An ordinary subprocess isolates memory but cannot enforce filesystem permissions by itself. Test the input boundary and restrict access where available.
5. The separate referee keeps the filled grid, key, miss streak and terminal decision. Accept exactly one action for an untried slot, log it immediately, and only then return hit/miss and whether to stop. Never respond to speculative checks. On a hit the player writes **its submitted letters** into its own board. A miss reveals nothing else. No guesses, reasoning or candidate scores go between personas. The creator receives the completed plays only after everyone finishes.

### A small reproducible policy

The following is an initial design to test on invented fixtures and separate development material. Fix it, its vocabulary files and its hash before round one. The weights below are engineering hypotheses. Choose thresholds for evidence accuracy and abstention on answerable and unsupported practice cases. Never fit them to the creator's target. Do not adjust them against training or final scores.

- **Spans.** For a first version support single ASCII words of length 3–9. Match whole tokens with Unicode-aware boundaries, ignoring case. Strip an English possessive suffix when the remainder is a standalone word. Disallow fragments of names with internal hyphens, apostrophes, digits or accented letters. Keep original case and offsets as evidence, uppercase for grid comparisons. Apply the same declared token grammar to creator eligibility and the independent availability audit. The player computes its own tokens from scratch.
- **Index.** Each occurrence belongs to a title or a sentence of a visible article. Index by word length. Drop function words and occurrences of a proposed answer that would make the clue fail the supplied answer-leak rule. Enforce known letters at their exact positions. Retain all surviving spans, including distractors. A slot entirely filled by the player's earlier confirmed letters can be submitted as such.
- **Rank.** One simple scoring proposal takes the distinct content words in a clue, excluding common function words. Give each term weight `1 + log((1 + D)/(1 + df))`, where `D` counts visible text units and `df` counts units containing it. Let `C` be the fraction of query weight found in the candidate's unit, and `N` the fraction found within three tokens on either side. Both are zero for an empty query. Use `0.60 C + 0.25 N + 0.10 I + 0.05 H` where `I` marks initial capitalization and `H` a title occurrence. Take the best occurrence of each distinct answer. Capitalization is a weak prior that may overvalue sentence starts. Inspect that failure mode on development data.
- **Decide.** For example, require two distinct shared content terms, or one shared term and a confirmed letter. Require a best score of at least 0.35 and a lead of at least 0.05 over the next distinct candidate, taking a missing runner-up as zero. Otherwise defer. This permits wrong guesses and sensible abstention. Evaluate full matches, plausible wrong answers, and unanswerable cases on development fixtures before freezing. A weak lexical reader may need a frozen synonym list or a local reranker if paraphrases always fail.
- **Choose and play.** Submit fully known slots first. Otherwise choose the supported guess with the largest lead, then best score, then most untried neighbors, then numerical slot order and Across before Down. Recompute after every hit. When nothing clears the threshold, send `""` for the next untried slot in canonical order. Count it as a miss. A deferred clue costs nothing until submitted. A submitted clue is never retried. No policy branch depends on the desired score, round, creator or private answer.
- **Stop.** The first streak of 3, 4 or 6 misses respectively ends the session even on the last slot. Any hit resets it. If all eight are attempted first, finish without giving up. A blank after two sports misses ends the game, even when five were already solved. A crash or malformed reply invalidates the run. It must never become an ordinary blank.

Only the access rule and the referee's streak threshold differ by persona. The [contract](../contract.md) describes the one-attempt and hit-feedback assumptions. A deterministic reader is easy to audit, but it has effectively perfect lookup, little common knowledge, no fatigue and weak paraphrase handling. A language model may answer from training despite missing story evidence. If tried as a development comparison, constrain it to choosing among visible spans, hold its version fixed and keep its outputs out of the official learning loop.

## A fictional example from source to guess

Suppose the entire practice day contains two sports reports. Each body has one sentence. These invented strings illustrate the method only.

| Report | Title | Body |
| --- | --- | --- |
| A | Orin wins Cedar Cup with penalty save | Goalkeeper Lina Orin denied Mara Reed from the spot in the Cedar Cup final. |
| B | Reed named Cedar Cup top scorer | Mara Reed won the scoring award. |

In report A the half-open, zero-based character spans `title[0:4]` and `body[16:20]` both read “Orin”. The title supports the win and the save. The body identifies the goalkeeper, opposing player and stage. Retain these locators and the story digest privately with the candidate. A checker can verify a text span mechanically. The claim that the goalkeeper saved a penalty requires the surrounding evidence.

| Proposed clue for ORIN | Editorial decision |
| --- | --- |
| Cedar Cup winner with a penalty save | Direct. The title supplies a distinctive event. |
| Goalkeeper Lina, who denied Mara in the Cedar Cup final | Direct. The body supplies the distinguishing names. This tests whether the extra reading matters. |
| Cedar Cup winner who kept a spot kick out | Indirect. A natural paraphrase preserves the event. Check it still distinguishes that goalkeeper from others on the day. |
| Cedar Cup star | Reject. Both four-letter surnames fit. A forced crossing can hide a bad clue. |
| Cedar Cup scoring hero | Reject. The scoring distinction belongs to Reed. Also, sc**orin**g contains the normalized answer, even though it is not a standalone occurrence. |

**Numerical check.** With no letters filled, tokenize these strings literally, lowercase for matching, keep singular and plural forms distinct, and omit only the function words `a, with, who, in, the` in the two direct queries. Keep all original tokens when counting distances. Treat each headline and each visible sentence as one unit. The following are calculations of the proposed score, rounded to three decimals. They are independent comparisons, never three plays used to pick a clue.

| Clue and reading view | Top two four-letter candidates | Expected action |
| --- | --- | --- |
| First direct clue, two titles only | ORIN 0.640, WINS 0.540 | Submit ORIN if this is the strongest open slot. SAVE appears in the clue itself. |
| Second direct clue, two titles only | ORIN 0.286, REED 0.286 | Defer. Both titles support Cedar Cup and neither identifies Lina. |
| Second direct clue, all four units | ORIN 0.856, REED 0.774 | ORIN now clears both tests. The words near Orin include both “Goalkeeper” and “Lina”. |

For the first row, the five query terms are `cedar cup winner penalty save`. Their weights total 6.910. The first title covers 4.811 of that weight and the three tokens after Orin cover 2.000. The title and capitalization bonuses add 0.15. Two candidates with the same score remain unresolved. A letter from a correct crossing can remove a rival but cannot make a missing fact appear.

## Clue production and safeguards

1. **Collect facts before prose.** Require a verified same-day source, original spelling, exact offsets into the retained text, who did what to whom, and context supporting each detail. Reject titles that overstate the body, navigation text, bare stopwords and guesses based on world knowledge. Check tense, negation, numbers, reported claims and the difference between a plan and an event. A proposed merger is not a completed deal.
2. **Draft a short direct and indirect option where both are fair.** Retain an identifying name, location, number or event for a direct clue. For an indirect clue give a supported paraphrase or another distinctive detail. A verbatim blank can work occasionally. Prefer varied surfaces and signal a shortened form or first name. Avoid unmarked puns, gratuitous obscure initials and making tragedy the punchline.
3. **Challenge both options.** Look for another same-length person, place or object that satisfies the same description in the day. Ask whether the crucial relation distinguishes them. If a plausible rival survives, add a specific hook or drop the option. Use independent fixed evidence checks, never trial plays by the official reader. Treat any model-based editorial check as fallible. Freeze its configuration and save decisions before selection. An unverifiable claim disqualifies a clue.
4. **Check the whole board.** Apply the [supplied leak test](../../init/check_puzzle.py) to each clue, including across punctuation and word boundaries. Also screen related forms and avoid placing another entry's answer verbatim in a clue. Recheck after changing a clue or slot. Prefer distinct events and a mix of roles, people, places and common nouns. Cross unfamiliar entries with approachable ones.
5. **Keep difficulty separate from coverage.** A persona might have access to an answer via a different title from the cited story. Check the full permitted vocabulary independently of the player's scores. Require eight accessible answers for everyone in the first experiment, as described in [the learning design](learning.md). Never replace clear clues with ambiguous ones to reduce solves.

## Tests before trusting a score

| Test | Expected evidence |
| --- | --- |
| Switch or remove the concealed key while holding the same public board, view and scripted referee replies | Identical actions through that fixed transcript. No call path reads the actual key. |
| Put a unique token in an off-topic body, URL, summary, hidden field or another persona's trace | No trace of it in the projected view or index. Changing only that hidden field leaves the player's decisions unchanged. |
| Put the same token in a permitted body, then in a headline | Only the specialist can retrieve it at first. Every persona can retrieve it after the headline edit. Test candidate presence separately from the final guess. |
| Give all personas the same toy text, permute the story order, then run A–B–A as fresh sessions | Canonicalized inputs yield the same actions up to each stop. Both A traces match exactly. |
| Give two strong same-length candidates that differ at a crossing | A confirmed letter eliminates the wrong one. A miss leaves the mask unchanged. Repeated words across articles do not count as competing answers. |
| Hit after two misses, threshold on final slot, all hits, all blanks | Streak resets, terminal flag matches the [checker](../../init/check_puzzle.py), a perfect reader can reach eight, and blank-only traces have lengths 3, 4 and 6. |
| Review the committed board without its sources, then reveal them | Record whether the clues stand alone, which alternative answers felt fair, whether each fact checks out and whether the solver enjoyed it. Keep human review outside the update and disclose whether it actually happened. |

For diagnostics, replay the observed transcript to count words attempted, wrong nonempty guesses, blanks, unreached slots and useful crossings. Check on development fixtures that title-only and full readers can diverge even when the answer appears in a headline. A perfect specialist advantage is neither required nor guaranteed. More text can introduce distractors. Report uncertainty about human enjoyment separately from player scores.

## Research log

| When (IST) | What was checked | Consequence |
| --- | --- | --- |
| 2027-01-01 03:00 | Read the supplied example and checker alongside the brief. Compared solver papers, the Berkeley repository and human crossword research. | Treat a blank as a real attempt. Keep candidate search separate from checking the submitted guess. |
| 03:01 | Read the news-centric generation paper, Clue-Instruct's annotation rubric, the BEA extraction paper, constructor guidance and work on news QA and abstention. | Tie each clue to a source span. Separate ambiguity, factual support and stylistic quality. Keep permission filtering upstream of retrieval. |
| 03:02 | Checked LMCrossword's full paper against its abstract and inspected the Berkeley walkthrough. | The widely quoted 93% figure measures characters in that setting. Use exact submitted words here. |
| 03:03–03:04 | Aligned span boundaries, score-independent availability checks and access rules with the learning design. Checked the invented source offsets, normalized clue leakage and weighted scores. | One fixed policy can change its guess from visible evidence without knowing a desired score. The worked example is arithmetic only. |
| 03:05 | Checked the study's sample size in §5.1, local file links and the example's token distances. | Keep all original tokens when measuring proximity. The example can serve as a future regression fixture. |
