# How to verify the one-page assessment

Open the [one-page assessment](../../submission/one-page.pdf) or inspect its [receipt](report_receipt.json). The last row shows the 1 January edition under the registered backup. The [date decision](date_decision.json) fixes the send date at 2 January 2027 IST.

`python run.py verify` checks the saved PDF using only Python 3.11 or newer. The PDF’s Subject field identifies the frozen experiment, the date decision and the three sets of verified plays. The printer writes the same inputs, file size and SHA-256 checksum to `report_receipt.json`. The Results view checks these values before offering the PDF or the assignment archive. For a deeper check, `python run.py reproduce` rebuilds the training and final decisions and replays each reader on those editions.

## What goes on the page

- [The discarded drafting trial](news.md#alternatives-tried) supplied the target answer to a local model. Of 148 saved drafts in that condition, 83 included the answer as a word. The figure excludes an eight-clue follow-up with the target masked. No generated clue entered an official puzzle.
- The caption pairs that first different choice with the largest absolute change among rates with observations in the preceding round. The [feedback audit](feedback_audit.md) tests which earlier hits actually changed the selection. The comparison table reports both the average distance and the number of matched training days when all three readers reached five or six.
- [The printer](../../tools/one_page.py) chooses the earliest training day on which the two creators chose differently. It highlights a changed clue or a new answer, irrespective of the scores. A change in one entry can affect several guesses through crossings and stopping. The illustration cannot isolate a single clue’s effect.
- Each rate starts with six prior observations. Only actual guesses, including blanks, contribute to the hits and attempts shown. A skipped clue supplies no evidence. The ending column uses all five updates.
- The training comparison omits the shared first puzzle. The next two dates compare the two **frozen** creators. Both comparisons count distance outside five or six solves per reader. Forecast error compares rates on the exact same attempted entries of the learning puzzles.
- The three final puzzles appear in date order. Each cell shows the number solved. Green means five or six. A live date shows the exact cutoff from the first eligible index. Scores cannot change the page’s choice of example or the final dates.
- The result language changes with the direction of the observed differences. Two follow-up dates and simulated readers limit any claim about new dates or a human audience.

## Reprint from the original evidence

The maintainer used CPython 3.14 and the versions in [report.txt](../../tools/report.txt) to compose the PDF. If reprinting, install these in a separate environment. The printer takes fonts from the local dashboard bundle. No network call is needed once the packages are installed.

```sh
python -m pip install -r tools/report.txt
python -B -m tools.one_page --check
```

This rebuilds the page in memory, checks the number of pages, required text, dates, result labels, text bounds, repository link and source identifier, then compares the bytes and receipt with the saved pair. The maintainer’s `--write` option creates the pair after [all release steps](release.md) have passed. Different versions of font and PDF software may change the binary. For everyday verification use the standard command above.

Each printing command independently replays the 17 boards. Its [verification record](benchmarks.md) includes completed checks, reader and attempt counts, the date protocol digest and the inspected PDF’s SHA-256. These do not increase the experimental sample size. A failed comparison keeps the completed proof steps.
