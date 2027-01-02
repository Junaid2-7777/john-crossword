# ![John Crossword](docs/assets/masthead.svg)

<p align="center">
  <a href="#clone-and-run"><strong>Quick start</strong></a> &nbsp;·&nbsp;
  <a href="#benchmarks"><strong>Benchmarks</strong></a> &nbsp;·&nbsp;
  <a href="#three-final-puzzles"><strong>Final puzzles</strong></a> &nbsp;·&nbsp;
  <a href="submission/one-page.pdf">One-page report</a> &nbsp;·&nbsp;
  <a href="docs/development.md">Developer guide</a> &nbsp;·&nbsp;
  <a href="docs/README.md">All guides</a>
</p>

**Can one crossword be equally challenging for three different readers?** John Crossword builds a puzzle from one day’s news, then learns from the guesses of sports, entertainment and current affairs readers. The goal is for **each reader to solve five or six of eight entries**. Seven is too easy.

## Clone and run

All you need is **Git** and **Python 3.11 or newer**. Choose a folder where you can save files.

```sh
git clone https://github.com/Junaid2-7777/john-crossword.git
cd john-crossword
python run.py
```

If your system uses `python3`, run `python3 run.py` instead. The dashboard opens in your browser on `127.0.0.1`. If it doesn’t, follow the link printed in the terminal. Press **Ctrl+C** to stop.

**Runs offline after cloning.** The dashboard, [6,798 articles from 22 dates](data/README.md), grammar analysis and clue banks are included. The engine uses Python’s standard library. No package installation, Node.js, GPU, API key or language model is required.

> [!TIP]
> The dashboard opens on **Replay** in training round five. Choose **Play → Reader challenge** to try the puzzle yourself, or **Learning → Round 2 → Trace feedback** to see why one clue changed.

<details>
<summary><strong>Preview the dashboard</strong> · Training round five</summary>

![The sports reader’s grid, guess history and scores for all three readers in Replay.](docs/build/replay.png)

</details>

## Benchmarks

**Full news coverage · 40,000 paired decisions.** Two versions of the puzzle creator saw the same options each day. One learned from earlier guesses. The other kept its starting estimates fixed.

<p align="center">
  <a href="docs/build/scale_registered.md"><img width="396" src="docs/assets/joint.svg" alt="All three readers hit the target 4.90 times as often with learning, 15,694 versus 3,204 puzzles."></a>
  <a href="docs/build/breakdown.md"><img width="396" src="docs/assets/distance.svg" alt="Mean distance fell 62.3%, from 0.79351 to 0.29941 words per reader."></a>
</p>

The learning creator finished closer to the target on **24,747** pairs, tied on **12,437** and finished farther away on **2,816**. Readers also left more clues untried after stopping, up from 1,897 to 4,058. [See results by reader and date →](docs/build/breakdown.md)

### Five-day practice trials

Each column covers **10,000 trials** with a different limit on articles per topic. Both creators start with the same puzzle. Rounds two through five give 40,000 pairs and 120,000 reader scores per creator. Bold marks the learning creator’s best results.

| Metric | Up to 10 | Up to 100 | Full |
| :--- | ---: | ---: | ---: |
| All three on target · learning | 15,686 | **15,745** | 15,694 |
| All three on target · fixed | 4,974 | 3,254 | 3,204 |
| Scores on target · learning | **87,810** | 87,527 | 87,687 |
| Mean distance ↓ | 0.30213 | 0.30199 | **0.29941** |
| Guess error ↓ | **0.07145** | 0.07222 | 0.07229 |

**Distance** counts words outside the target. Five or six correct answers give a distance of zero. Four or seven give one. **Guess error** is the [Brier score](docs/build/policy.md) for predicting whether a reader will get an attempted clue right. Lower is better for both.

### Highlights across studies

| Study and measure | Baseline | Best result |
| :--- | ---: | ---: |
| [20 Dec 2026](docs/build/rate_study.md#who-moved-closer) · all three on target out of 5,000 | 173 fixed | **3,608 (72.16%)** |
| [Ten-day trials](docs/build/ten_day.md#scores-by-policy) · all three on target out of 1,280 on days 6–10 | 14 fixed | **923 (72.11%)** |
| [Training order](docs/build/sequence_study.md) · all three on target across 151,200 schedules | 0 initially | **76,938 (50.88%)** |
| [Five training rounds](docs/build/training.md) · guess error over 96 attempts ↓ | 0.1400 initially | **0.0984** |
| [Two follow-up dates](docs/build/followup.md) · mean distance over 6 scores ↓ | 1.000 fixed | **0.500** |
| [Clue types](docs/build/transfer.md) · mean distance over 512 searches ↓ | 0.6478 with two groups | **0.4655** with five |

**How much did extra training help?** In the ten-day trials, freezing the estimates after five updates produced 908 successes in 1,280 decisions. Continuing to learn added 15. In the separate five-round training run, the learning creator predicted guesses more accurately, but both creators averaged **0.583** words outside the target in rounds two through five.

<details>
<summary><strong>Benchmark scope and limitations</strong> · 90,000 trials across ten news dates</summary>

The [practice benchmark](docs/build/scale_registered.md) covered **450,000 paired decisions** and **2,229,804 simulated reader sessions** across three engine revisions and three reading budgets. All nine combinations reused the same ten news dates.

The best practice date comes from the full-coverage trials. In the training-order study, each schedule held one date out of training. Five updates produced the most joint successes, while three gave the lowest mean distance. The 151,200 schedules used just 78 distinct puzzles. These results give limited evidence about new dates or human solvers.

[Practice schedule](docs/build/scale.md) · [All nine benchmark runs](docs/build/scale_registered.md) · [Effect of clue order](docs/build/order_study.md) · [Benchmark history](docs/build/benchmarks.md)

</details>

## Three final puzzles

The creator stopped learning after five updates and chose all three puzzles before any final play. **Five of nine scores** reached the target. On **1 January 2027**, every reader solved **six of eight** entries.

| Reader | [28 Dec 2026](submission/final-1.json) | [29 Dec 2026](submission/final-2.json) | [1 Jan 2027](submission/final-3.json) |
| :--- | ---: | ---: | ---: |
| Sports | **5** | 7 | **6** |
| Entertainment | 4 | 4 | **6** |
| Current affairs | 7 | **6** | **6** |
| **On target** | 1 of 3 | 1 of 3 | **3 of 3** |

**Play without spoilers.** Open **Play** and select **Finals · 3 puzzles** in the date picker. The linked files above include the solutions and every guess. Choose **Results → Files** to download all five submission files together.

<details>
<summary><strong>How we chose and evaluated the final puzzles</strong></summary>

The [registered fallback](docs/build/release.md) used 1 January for a **2 January 2027 IST submission**. Both early 2 January inventories yielded only seven eligible sources for eight entries. The author had seen some 1 January headlines during research. The engine first used that edition after training.

On the nine final scores, the [prediction error for reaching the target](docs/build/target_forecast.md) fell from **0.2400 to 0.2103**. Both forecasts used the same puzzles. There was no fixed-creator comparison of final puzzle choices. Two AI reviewers assessed the clues after play. There was no human playtest.

</details>

[One-page report](submission/one-page.pdf) · [Improvement log](submission/improvement.md) · [Final clue reviews](docs/build/final_review.md) · [Source audit](docs/build/source_audit.md)

## How it learns

1. **Build the grid.** The [clue writer](docs/build/news.md) extracts answers and clues from credited passages. The [grid search](docs/build/geometry.md) fits eight answers from eight different events into a connected 9×9 crossword.
2. **Choose the difficulty.** The [creator](docs/build/policy.md) estimates how likely each reader is to solve a clue. It tracks two rates for full articles and three for different levels of headline support.
3. **Simulate the readers.** Each [reader](docs/build/player.md) sees all selected headlines, full stories in its topic and its own confirmed letters. Sports, entertainment and current affairs readers stop after 3, 4 and 6 consecutive misses respectively. A blank counts as a miss.
4. **Update the estimates.** Each attempted clue contributes a hit or miss to its group. Skipped clues and your personal guesses never affect training.

### One clue, two outcomes

Four hits in round one raised the estimated success rate for partial headline hints from **50% to 70%**. In round two, the creator kept the grid, answers and seven clues. Only **1 Down** changed.

| Clue for VOYAGER | Who solved it |
| :--- | :--- |
| OpenAI opens advanced AI models to selected partners under ___ | All three readers |
| OpenAI announced a new programme called ___ | Current affairs only |

Only the current affairs reader could read the full article. In **Trace feedback**, remove any one of those four hits and the original clue returns. [Inspect the decision →](docs/build/training.md#why-one-word-changed)

## Run and verify experiments

| Task | Command |
| :--- | :--- |
| Simulate one practice date | `python run.py practice 2026-12-18` |
| Compare creators over 100 trials | `python run.py benchmark --trials 100 --budget full` |
| Repeat the five training rounds and controls | `python run.py train` |
| Check 17 boards and replay 51 reader sessions | `python run.py verify` |
| Recreate the final puzzles and improvement log | `python run.py reproduce` |
| Check the saved benchmark archives | `python -B -m tools.benchmarks check --archives` |

> [!NOTE]
> Run commands from the repository root. Experiments and verification append measurements to [`benchmarks.json`](benchmarks.json), even with a separate `--home`. The private journal lives in `.local/` and exports go to `runs/`.

## Guides and reference

| Goal | Guide |
| :--- | :--- |
| Play or inspect a puzzle | [Free play and reader challenges](docs/build/play.md) · [Trace feedback](docs/build/decision.md) |
| Run the app or recover a saved job | [Local setup and recovery](docs/build/local.md) · [Storage](docs/build/storage.md) |
| Work on the code | [Developer guide](docs/development.md) · [Tests and dashboard build](docs/development.md#check-a-change) |
| Review the evaluation | [Assignment requirements](docs/contract.md) · [Release procedure](docs/build/release.md) · [Verification](docs/build/proof.md) |
| Explore the research | [Documentation index](docs/README.md) · [Study results](docs/build/studies.md) · [Development log](docs/log.md) |

[MIT License](LICENSE) · [Article credits and terms](data/README.md) · [Back to quick start ↑](#clone-and-run)
