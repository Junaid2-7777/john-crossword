# John Crossword

John Crossword builds a **9×9 crossword from one day’s news**. Three simulated readers tackle the same puzzle with different reading lists. The engine learns from their guesses to keep the difficulty in a narrow range. **Each reader should solve five or six of the eight entries.**

[Clone and run](#clone-and-run) · [Benchmarks](#benchmarks) · [Final puzzles](#three-final-puzzles) · [One-page report](submission/one-page.pdf) · [Developer guide](docs/development.md) · [All guides](docs/README.md)

## Clone and run

You need Git and **Python 3.11 or newer**. Clone into a folder where you can save files.

```sh
git clone https://github.com/Junaid2-7777/john-crossword.git
cd john-crossword
python run.py
```

If your system uses `python3`, run `python3 run.py` instead. The dashboard opens in your browser on `127.0.0.1`. If it doesn’t open, follow the link printed in the terminal. Press **Ctrl+C** in that terminal to stop the server.

The app runs **offline** with Python’s standard library. The dashboard, [6,798 articles from 22 dates](data/README.md), grammar analysis and clue banks are included. You can play and replay experiments without Node.js, an API key, a GPU or a language model.

Open **Play → Reader challenge** to try a puzzle with a reader’s news access and miss limit. To see how the engine chose a clue, open **Learning → Round 2 → Trace feedback**.

<details>
<summary>Preview the dashboard</summary>

![The fifth training round in Replay, showing the sports reader’s grid, guess history and scores for all three readers.](docs/build/replay.png)

</details>

## Benchmarks

With full news coverage, **all three readers reached the target 4.90× as often** when the engine learned from earlier guesses. Learning also reduced the average distance from the target by **62.3%**, from 0.79351 to 0.29941 words per reader.

### Five-day practice trials

Two versions of the puzzle creator choose from the same options each day. One updates its estimates after each round. The other keeps its starting estimates fixed. Each row covers 10,000 trials. Excluding the identical first round leaves **40,000 puzzle pairs** and **120,000 reader scores per version**.

| Articles per topic | All three on target (learning) | All three on target (fixed) | Individual scores on target | Mean distance ↓ | Guess error ↓ |
| :--- | ---: | ---: | ---: | ---: | ---: |
| Up to 10 | 15,686 | 4,974 | **87,810** | 0.30213 | **0.07145** |
| Up to 100 | **15,745** | 3,254 | 87,527 | 0.30199 | 0.07222 |
| Full coverage | 15,694 | 3,204 | 87,687 | **0.29941** | 0.07229 |

The last three columns describe the learning creator. Bold marks its best results. **Distance** is zero for five or six correct answers and one for four or seven. **Guess error** is the [Brier score](docs/build/policy.md) for predicting whether each attempted answer would be correct. Lower is better for both measures.

With full coverage, the learning creator finished closer to the target on **24,747** pairs, tied on **12,437** and finished farther away on **2,816**. Readers also left more clues untried after stopping, up from 1,897 to 4,058. [Results by reader and date](docs/build/breakdown.md)

### Benchmark highlights by study

| Study | Measure | Comparison | Best result |
| :--- | :--- | ---: | ---: |
| [Best full-coverage practice date](docs/build/rate_study.md#who-moved-closer) · 20 Dec 2026 | All three on target out of 5,000 | 173 fixed | **3,608 (72.16%)** |
| [Ten-day trials](docs/build/ten_day.md#scores-by-policy) · days 6–10 | All three on target out of 1,280 | 14 fixed | **923 (72.11%)** with continued learning |
| [Training order](docs/build/sequence_study.md) · 151,200 schedules | All three on target on a new date | 0 before training | **76,938 (50.88%)** after five updates |
| [Five training rounds](docs/build/training.md) · 96 guesses | Guess error ↓ | 0.1400 initially | **0.0984** after feedback |
| [Two follow-up dates](docs/build/followup.md) · 6 scores | Mean distance ↓ | 1.000 fixed | **0.500** after five updates |
| [Clue types](docs/build/transfer.md) · 512 searches | Mean distance ↓ | 0.6478 using two groups | **0.4655** using five groups |

**How much did extra training help?** In the ten-day trials, freezing the estimates after five updates already produced **908 of 1,280** successes. Continuing to learn added 15.

**Did better predictions improve the training scores?** The creator predicted individual guesses more accurately, but both versions averaged **0.583** words outside the target in rounds two through five.

**How broad is the evidence?** The [practice benchmark](docs/build/scale_registered.md) covered **90,000 trials**, **450,000 paired decisions** and **2,229,804 simulated reader sessions** across three engine revisions and three reading budgets. All nine combinations reused the same ten news dates. The training-order study reused 78 distinct puzzles. The results give limited evidence about new dates or human solvers.

[Practice schedule](docs/build/scale.md) · [All nine benchmark runs](docs/build/scale_registered.md) · [Effect of clue order](docs/build/order_study.md) · [Benchmark history](docs/build/benchmarks.md)

## Three final puzzles

The creator stopped learning after five updates and selected all three puzzles before any final play. **Five of nine scores** reached the target. On **1 January**, all three readers solved **six of eight** entries.

| News date | Sports | Entertainment | Current affairs | Readers on target |
| :--- | ---: | ---: | ---: | ---: |
| [28 Dec 2026](submission/final-1.json) | **5** | 4 | 7 | 1 of 3 |
| [29 Dec 2026](submission/final-2.json) | 7 | 4 | **6** | 1 of 3 |
| [1 Jan 2027](submission/final-3.json) | **6** | **6** | **6** | **3 of 3** |

The linked files include solutions and every guess. To play without spoilers, open **Play** and select **Finals · 3 puzzles** in the date picker. Open **Results → Files** to download all five submission files together.

The [registered fallback](docs/build/release.md) used 1 January for a **2 January 2027 IST submission**. Both early 2 January inventories yielded only seven eligible sources for eight entries. The author had seen some 1 January headlines during research. The engine first used that edition after training.

On the nine final scores, the [prediction error for reaching the target](docs/build/target_forecast.md) fell from **0.2400 to 0.2103**. Both forecasts used the same puzzles. There was no fixed-creator comparison of final puzzle choices. Two AI reviewers assessed the clues after play, with no human playtest.

[Improvement log](submission/improvement.md) · [Final clue reviews](docs/build/final_review.md) · [Source audit](docs/build/source_audit.md)

## How it learns

1. **Build the grid.** The [clue writer](docs/build/news.md) extracts answers and clues from credited passages. The [grid search](docs/build/geometry.md) fits eight answers from eight different events into a connected crossword.
2. **Choose the difficulty.** The [creator](docs/build/policy.md) uses five estimates of how likely a reader is to solve a clue. Two cover full articles and three cover different levels of headline support. It favors puzzles that bring all three readers close to the target.
3. **Simulate the readers.** Each [reader](docs/build/player.md) sees all selected headlines, full stories in its topic and its own confirmed letters. Sports, entertainment and current affairs readers stop after 3, 4 and 6 consecutive misses respectively. A blank counts as a miss.
4. **Update the estimates.** Each attempted clue contributes a hit or miss to its group. Skipped clues and your personal guesses never affect training.

**See one decision change.** In round two, four earlier hits raised the estimate for partial headline hints from 50% to 70%. The creator changed only the clue for **VOYAGER**. Two readers left it blank. Remove any one of those hits in **Trace feedback** and the original clue returns. [Follow the decision](docs/build/training.md#why-one-word-changed)

## Run and verify experiments

Run these commands from the repository root. Experiments and verification append measurements to [`benchmarks.json`](benchmarks.json), even with a separate `--home`. The private journal lives in `.local/` and exports go to `runs/`.

| Task | Command |
| :--- | :--- |
| Play one practice date with the simulated readers | `python run.py practice 2026-12-18` |
| Compare learning and fixed choices over 100 trials | `python run.py benchmark --trials 100 --budget full` |
| Repeat the five training rounds and controls | `python run.py train` |
| Check 17 boards and replay 51 reader sessions | `python run.py verify` |
| Recreate the final puzzles and improvement log | `python run.py reproduce` |
| Check the saved benchmark archives | `python -B -m tools.benchmarks check --archives` |

## Guides and reference

| Goal | Guide |
| :--- | :--- |
| Play or inspect a puzzle | [Free play and reader challenges](docs/build/play.md) · [Trace feedback](docs/build/decision.md) |
| Run the app or recover a saved job | [Local setup and recovery](docs/build/local.md) · [Storage](docs/build/storage.md) |
| Work on the code | [Developer guide](docs/development.md) · [Tests and dashboard build](docs/development.md#check-a-change) |
| Review the evaluation | [Assignment requirements](docs/contract.md) · [Release procedure](docs/build/release.md) · [Verification](docs/build/proof.md) |
| Explore the research | [Documentation index](docs/README.md) · [Study results](docs/build/studies.md) · [Development log](docs/log.md) |

The code is available under the [MIT License](LICENSE). The included articles have separate [publisher credits and terms](data/README.md).
