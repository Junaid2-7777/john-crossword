# John Crossword

One day’s news, eight crossing answers, three readers. Each reader gets the same 9×9 puzzle and a different reading list. The creator tries to get **each reader to five or six correct**. Seven is too easy.

## Run it locally

In a writable checkout with Python 3.11 or newer, run

```sh
python run.py
```

The command starts the engine on `127.0.0.1` and opens the bundled Next.js dashboard. Keep the terminal open. Press Ctrl+C to stop. If your browser doesn’t open, follow the printed link or use `python run.py --no-browser`.

**[One-page report](submission/one-page.pdf)** · [Five-round improvement log](submission/improvement.md) · [Final puzzles and scores](#three-final-puzzles) · [Data and sources](data/README.md)

All 6,798 full articles from 22 dates are included. The same frozen creator chose all three final puzzles before any final play. These files meet the previous-day rule for a [**2 January 2027 IST submission**](docs/build/release.md).

<details>
<summary>See the desktop replay from the fifth training round</summary>

![The sports reader solves 2 Down. The board and recorded guesses sit beside the three scores and the creator’s last update.](docs/build/replay.png)

</details>

The saved editions, grammar analysis, clue banks, player, icons and fonts are included. **No LLM, API key, GPU, Node installation or network connection is needed.** Only opening a publisher or repository link takes you outside the local app. The publisher’s [article credits and terms](data/README.md) are separate from the software [license](LICENSE).

**What learns?** Python updates five success rates from guesses. Rules write the clues, and a fixed reader ranks words from the text it can see. No LLM generated the shipped clues or makes decisions in this loop. A small local spaCy model supplied the saved grammar analysis. [Discarded drafting experiments](docs/build/news.md#alternatives-tried) and [AI reviews of finished clues](docs/build/wording_review.md) are documented separately.

| In the dashboard | Try this |
| --- | --- |
| **Replay** | Pick a reader. Step through guesses, inspect the evidence behind a miss and see which letters were confirmed. Open Grid search to watch the eight placements. Below the attempts, open **Clue order** and pick a score to see how a different first clue could change the outcome. |
| **Learning** | Pick a round after the first. Use **Trace feedback** to remove one earlier guess or **Try the rates** to switch whole groups on and off. Compare the proposed puzzles and open a score to inspect its forecast. |
| **Play** | Solve on a blank board or use a reader’s article access and miss limit. Personal guesses never train the creator. |
| **Run tests** | Choose a practice puzzle or up to 100,000 five-day trials. Change the reading budget, layout sample and search interval. Pause, save or resume a job. |
| **Results** | Inspect a paired control or compare studies. In **Wording**, read each clue before revealing the answer, both saved AI reviews and the source passage. |
| **Runs · News** | Export a run, browse the benchmark log, search across dates or open any credited article. |

## Three final puzzles

The target is five or six correct answers for **each** reader. Bold scores are in range. Each link opens a puzzle with its clues, source URLs, solution and every guess.

| News date | Sports | Entertainment | Current affairs | In range |
| --- | ---: | ---: | ---: | ---: |
| [2026-12-28](submission/final-1.json) | **5** | 4 | 7 | 1 / 3 |
| [2026-12-29](submission/final-2.json) | 7 | 4 | **6** | 1 / 3 |
| [2027-01-01](submission/final-3.json) | **6** | **6** | **6** | 3 / 3 |

Five of nine scores reached the target. Both early 2 January inventories provided candidates from only seven of the eight distinct sources required. The [registered backup](docs/build/date_decision.json) used 1 January. The author had seen some 1 January headlines during discovery. The engine first used that edition after training.

**Try one without spoilers.** Open **Play** and use the date picker to select **Finals · 3 puzzles**. Choose **Reader challenge** to play with a reader’s news access and miss limit. In **Results → Evaluation → Final puzzles**, select a date, choose a reader and drag the slider. **Inspect guess** compares the evidence available to each reader.

**Get the files.** In **Results → Files**, choose **Download all five files**. Use **Run local check** or `python run.py verify` to check all 17 boards, including controls, and replay 51 reader sessions. Run `python run.py reproduce` for a fresh offline copy of the three JSONs and improvement log under `runs/`.

See [all 24 clue reviews](docs/build/final_review.md), [checks for repeated stories and answers](docs/build/source_audit.md) and [the prediction errors for each reader](docs/build/target_forecast.md). The readers are simulations. Two AI reviewers independently assessed wording after play. There was no human playtest.

## Start with one real decision

The dashboard opens on the fifth training puzzle. Switch to **Learning → round 2 → Trace feedback**. Four correct guesses on the first day raised the estimate for partial headline hints from 50% to 70%. This changed one clue, **VOYAGER**. Two readers then left it blank. Omit any one of the four earlier hits and the original clue returns.

The [five-day run](docs/build/training.md) used 1,617 full articles. After the shared start, both creators averaged **0.583 words outside the target**. The learner got all three readers into range on **0 of 4** boards, the control on **1 of 4**. Learning helped on one day, tied on one and hurt on two. See the [code-written log](submission/improvement.md) or repeat the five updates and controls with `python run.py train`.

The creator got better at predicting individual guesses. Mean squared error fell from **0.1400 to 0.0984** on the same 96 attempted clues. The updates slightly worsened the [forecasts for the 5–6 target](docs/build/target_forecast.md). On those same four boards, mean squared error rose from 0.2449 to 0.2488 across 12 reader scores. On the nine final plays the corresponding error fell from 0.2400 to 0.2103. Both forecasts use the same final puzzles, so this checks prediction quality alone.

On [two later dates](docs/build/followup.md) the frozen learner came closer both times. Average distance fell from **1.000 to 0.500**, with four of six reader scores in range versus two for the control. Current affairs still solved seven and eight. Neither board hit all three targets together. Two dates give a limited test of transfer.

**Why learn five rates?** On [two extra news dates](docs/build/transfer.md), we compared four ways to use the same training attempts. Separating clue types brought the average 0.182 words closer than grouping results only by article access. The 512 selections with five rates produced 188 distinct boards. Just 17 selections put all three readers in range, all from six boards on 31 December.

## How it learns

A sports reader can read a match report. A film reader may know only the headline. The word at a crossing can be identical in two candidate puzzles, yet a score from the headline and a detail buried in the report make very different clues.

1. **Build the candidates.** The [editor](docs/build/news.md) extracts answers and clue variants tied to passages. A small local spaCy model analyzes grammar when importing fresh articles. The [constructor](docs/build/geometry.md) searches for legal connected grids using answers from eight different events.
2. **Choose before play.** The [creator](docs/build/policy.md) tracks five hit rates. Two describe clues for readers with the full story and three describe clues with different levels of headline support. It computes the distribution of possible scores under each reader’s stopping rule and minimizes expected distance outside 5–6 with extra weight on the worst reader.
3. **Let the readers try.** The [fixed player](docs/build/player.md) sees the masked grid, clues, all headlines and full stories in its topic. It ranks possible guesses from that text. A separate referee confirms hits. A blank counts as a miss. The sports, entertainment and current affairs readers stop after 3, 4 and 6 consecutive misses.
4. **Update from attempts.** Add each hit and miss to its group. Untried entries add nothing. The next puzzle uses the updated rates. The control keeps the original rates on the same news and layout pool.

A simulated reader can exploit repeated wording and miss a paraphrase a person would understand. Repeated trials on a date explore more puzzle choices. They do not create more independent dates.

## What changed in practice

We tested [three engine revisions](docs/build/scale_registered.md) at three reading budgets with 10,000 five-day trials per combination. The 90,000 trials produced 2,229,804 reader plays on ten earlier dates with 3,178 articles.

The table uses the final revision’s 10,000 full-reading trials. Both creators started with the same puzzle in each trial. In rounds two through five they chose from the same options on the same dates.

| After the first update | Learning | Fixed |
| --- | ---: | ---: |
| Puzzles where all three readers hit the target | 15,694 / 40,000 | 3,204 / 40,000 |
| Average words outside the target per reader | 0.299 | 0.794 |
| Clues left untried after stopping | 4,058 | 1,897 |

Learning moved the average closer and more than doubled the number of untried clues. The [reader breakdown](docs/build/breakdown.md) shows a particular risk for entertainment fans. Their scores fell below five on 5,287 more occasions. The [practice schedule](docs/build/scale.md) explains the reading budgets, repeated news dates and when matching choices share a play.

**Do extra rounds help?** In [256 ten-day trials](docs/build/ten_day.md), the creator that kept learning got all three readers in range on 686 of 1,024 puzzles on days seven to ten. Freezing after five updates got 671, restarting got 679 and keeping the original estimates got 13. Continuing made a small difference on these dates. The assignment uses exactly five updates.

**Which feedback mattered most?** Across [all 32 combinations of rates](docs/build/rate_study.md), learning how often strong headline hints led to a correct guess accounted for about three quarters of the improvement in distance. Its average contribution was 0.371 of the total 0.494 words per reader. Learning the rate for weak headline hints moved scores 0.006 words farther away on average. The calculation considers all 120 orders of adding the five rates, keeping the earlier guesses fixed.

**Does clue order explain the gain?** Giving [every order](docs/build/order_study.md) equal weight reduced the learner’s advantage from 0.494 to 0.296 words per reader. In [5,872 pairs](docs/build/studies.md#could-the-choice-of-first-clue-reverse-the-result) the learner stayed closer even with its least favorable order against the control’s best. The control did that in 478 pairs. Clue order could reverse the winner in 23,616. These are calculations on the same saved boards.

**Was a later date simply easier?** We also kept the [scoring day fixed](docs/build/sequence_study.md) and tried every ordering of five other practice dates. Mean distance fell from 0.867 at the start to 0.237 after one update and 0.211 after five. The lowest mean was at three updates. Five updates gave the most joint successes. Over all 151,200 schedules, the single search per date produced just 78 distinct puzzles. The result improved on seven dates, tied on one and worsened on two.

## Repeat a practice run

```sh
python run.py practice 2026-12-18
python run.py benchmark --trials 100 --budget full
python -B -m tools.benchmarks check
```

A trial contains five matched pairs. The first pair shares the initial state. When learning and control choose the same practice puzzle, they share the same three deterministic plays. Official evaluation launches a fresh Python process for every reader and control.

Experiments save a private journal in `.local/`. Console exports go under `runs/`. Measurements append to [benchmarks.json](benchmarks.json) even with a separate `--home`. This intentionally changes the local working copy. [Recovery](docs/build/local.md) · [Benchmark history](docs/build/benchmarks.md)

## Evidence and development

Use the [documentation index](docs/README.md) for the research, alternatives, controls, limitations and code. The [assignment audit](docs/contract.md) maps the engine to the original requirements. The [release procedure](docs/build/release.md) separates practice, the required five updates and the final dates. See the [chronological log](docs/log.md) for every major change.

Run `python -B -m unittest discover -s tests` for the Python suite. The [developer guide](docs/development.md) maps the code, explains which files the release checks by hash, and covers rebuilding and testing the bundled dashboard.
