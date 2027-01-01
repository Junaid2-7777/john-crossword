# Will the final clues make sense to a reader?

Protocol written before collecting the five training editions. This separate editorial check begins **after** final puzzle publication. It cannot influence a choice, correction, play, score, date, or learning update.

## First read

Use all 24 final clues, including any close repeats. Sort by a SHA-256 digest of the date, length and wording, then number them. Each reviewer sees only that number, the news date, answer length and clue. Do not give them the source, solution, topic label, grid, crossing letters, player results or the other reviewer’s marks. Ask two fresh sessions of the same AI model to complete the task independently without search or other tools.

Use the [earlier wording review](wording_review.md#blind-review) rubric. Treat normal crossword fragments as acceptable. A difficult fact can make a good clue when the reader can tell what they are being asked to name.

| Mark | Meaning |
| --- | --- |
| `-` | No wording or specificity concern on first reading |
| `R` | Awkward wording, grammar or distracting capitalization |
| `S` | Unclear request or insufficient detail to distinguish plausible answers of that length |
| `RS` | Both R and S |

Each session returns its own ordered JSON array, with `item`, `flag` and `note`. Require a short reason for each flag. Keep disagreements. The primary count is the number of clues with **no flag from either reviewer** out of 24. Also report how often one or both readers flagged a clue, exact agreement, both readers’ category counts and the number of unflagged clues by puzzle.

## Source check after the ratings

Lock both sets of marks first. Then open every answer and its linked passage. Check the role, event, date, topic and whether the claim follows from the source. Describe any issues and their likely effect on play. Preserve all 24 entries and both initial ratings even when the passage resolves an ambiguity. The author can use other local passages to check context. Report factual or topic issues separately from the masked reading.

These are two AI judgments of readability. No human playtest is implied. Neither reviewer has the full reading privileges of the actual puzzle agents, and both can share model biases. The human play and reader challenge modes are available for a judge's own assessment.

## Recheck the review

Run `python -B -m tools.final_review --packet` to reproduce the masked sheet after publication. The maintainer saves that JSON as `packet.json` alongside `A.json` and `B.json` in a private folder and uses `python -B -m tools.final_review --write FOLDER` once.

Use `python -B -m tools.final_review --check` to validate the final files, masked packet, saved ratings, selected clue variants, article spans and counts. Add `--reveal` to print the 24 evidence passages. The [benchmark record](benchmarks.md) keeps the flags, counts and fingerprints. Its entries add no player trials. The check can reproduce the evidence and the arithmetic. Reader judgments are subjective.
