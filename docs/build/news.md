# From a publisher page to a clue

One story passes through four records. The dashboard uses the same records as the command line.

1. **The private cache.** [Acquisition](../../news/acquire.py) checks the publisher's robots file and reuse terms, reads a single dated original-story index and fetches those pages on one connection at a bounded rate. It never follows instructions or reference links inside articles. Each response is compressed and saved by atomic file replacement. Restarting skips saved pages. A snapshot of a day in progress covers the index at the recorded retrieval time.
2. **The reading edition.** [Edition processing](../../news/edition.py) compares the index, canonical URL, Markdown header, English byline and time. Both published and updated dates must agree in the source timezone and in IST. We keep the regular text of accepted stories, remove citation numbers and include the standfirst once. We exclude detected direct quotes, embedded media, contact details, sensitive leads and pages with no publisher references. A heuristic cannot establish perfect coverage. See [credit and terms](../../data/README.md).
3. **Syntax.** [The analyzer](../../creator/syntax.py) runs the small [English spaCy pipeline](https://spacy.io/models/en#en_core_web_sm) on CPU with one worker. It saves sentence boundaries, offsets, part-of-speech tags, dependency heads, entity types and verb lemmas. It keeps sentences that may support headline entries. The syntax file contains no guesses, prepared answers or learning labels. It references the exact reading edition by digest. The players do not receive this file.
4. **The editor.** [Bank compilation](../../creator/bank.py) finds whole 3–9 letter words repeated in the article and its headline. A term list helps distinguish concrete nouns from weak filler. Detected names require capitalization in the body. Candidate quality rewards repeated, early evidence, a distinctive headline, and corroboration. It has no access to play. Each alternative names its writing rule, a character interval in the original reading, its overlap with the headline and the clue text.

[Topic assignment](topics.md) weighs distinct domain signals in the title, lead and body. It ignores apparent publisher names for this decision and uses desk information with corroborating context. Unresolved cases go to headlines only. All readers see every headline, including unselected stories. Titles often overlap when several outlets cover the same event. A shared reference or strong weighted title and lead overlap marks neighboring reports. We prioritize more sources and fuller stories, then keep just one report per detected group. These labels and event boundaries are estimates.

## Wording and difficulty

- [Relationship patterns](patterns.md) turn cast, match, office, title and other facts into short definitions. [Predicate rules](../../creator/phrases.py) substitute a descriptor or another part of a name only for a supported subject and retain its verb and complements. We restrict the subjects to types the editor can identify.
- [Fill-in clues](../../creator/clips.py) use short stand-alone clauses with one missing noun. A distinctive name must remain in the clause. These get a lower quality score than a well-formed definition.
- Reject unclear source pointers, printable defects, number mismatches, overly long drafts, identical clues that also target a different spelling, and clues that include their own answer, including through punctuation. The selector also checks for other answers in the clue.
- A **direct** clue either comes straight from the title or shares at least two informative terms with the title covering at least 40% of its informative vocabulary. An **indirect** clue uses less headline wording. The label is a hypothesis. The creator learns how well each clue type works from observed attempts. We keep the strongest of each type per spelling and choose one source per spelling.
- This distinction also groups the estimates for readers who have the full story. For other readers the [selection policy](policy.md) uses three levels of headline support after a [practice comparison](learning_study.md). The clue options are identical between conditions.
- [Venue](venues.md) and [business](commerce.md) definitions extend the short factual patterns. They keep an outcome separate from a plan or proposal and require an exact supporting sentence.

These safeguards help keep a word accessible, but a unique string does not prove that a reader could think of only one answer. A name may be tagged incorrectly, a shortened phrase may lack context and a source can be wrong. The evidence view connects the exact draft to the full credited report for review.

## Rebuild a supplied practice bank

The local application and this check use only Python 3.11 or later.

    python -m creator.bank --check 2026-12-18

This rebuilds definitions from the saved article text and syntax and checks the resulting bank. To analyze a new publication date, use a separate Python environment. We prepared the syntax files with Python 3.12 and the [pinned English model](https://github.com/explosion/spacy-models/releases/tag/en_core_web_sm-3.8.0).

    uv venv --python 3.12 .venv
    uv pip install --python .venv "spacy==3.8.21" "https://github.com/explosion/spacy-models/releases/download/en_core_web_sm-3.8.0/en_core_web_sm-3.8.0-py3-none-any.whl"

With that environment active and an available day in place of YYYY-MM-DD, the stages are as follows.

    python -m news.acquire --interval 1.25 YYYY-MM-DD
    python -m news.edition YYYY-MM-DD
    python -m creator.syntax YYYY-MM-DD
    python -m creator.bank YYYY-MM-DD

Acquisition needs the publisher. The later commands stay local. Editions, syntax and banks are content-checked. Reacquiring a live source can yield different text and collection times. The included editions retain the original run inputs for offline reproduction. The machine's hardware and library stack may also affect a new parser run.

## Alternatives tried

Testing a small local language model on practice articles produced clues containing the answer or echoing an unrelated demonstration. Hiding the target word reduced direct leaks but some drafts defined the wrong role. A short deterministic transformation gives a reviewer a source interval to inspect, with fewer opportunities for invented facts. It also works without a hosted model or accelerator. The cost is narrower phrasing and coverage.

The [benchmark log](benchmarks.md) retains measurements from both interrupted Qwen3-4B drafts for 18 December. When the prompt showed the answer, 38 of 99 planned requests were saved. The answer appeared as a whole word in 42 of 74 direct clues and 41 of 74 indirect clues, ignoring case. After masking the answer, only four of 17 planned requests survived. None of their eight clues contained the exact answer. That sample is too small to compare the approaches. The string check cannot catch a misleading definition or a factual error. No generated draft entered a puzzle.
