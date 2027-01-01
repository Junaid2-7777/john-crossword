# What changed over the five training days?

**The creator predicted hits more accurately. Mean distance from the target was unchanged.** On 22–25 December 2026, each creator put seven of 12 reader scores inside 5–6. Each was seven words outside the range in total, or **7/12 = 0.583 words per reader**. The learner chose a different puzzle on all four days. It helped on one, tied on one and hurt on two.

The [registered design](../experiment.json) fixes the starting rates, code, searches, dates and reader rules. The 21–25 December sweep retained 1,617 full [AllIndia.news](https://allindia.news/license/) articles with 443,563 body words from 3,064 indexed entries. The five days had 735 answer candidates and 820 clue variants in total. The learner received only guesses on its own puzzles. After all five rounds, independent controls used the original rates on the same daily options. No control result entered the counts.

## Why one word changed

Open **Learning** in the local dashboard. Choose the training run and round **2**, dated 22 December. It is the first opportunity for feedback to affect a choice.

1. **Read the evidence.** On 21 December the entertainment and current affairs readers both solved **PHILLIPS** and **ENGLAND** with partial hints in the headlines. These are four hits across two answers. The creator started with three hits and three misses as smoothing counts. The estimate moved from 3/6 to 7/10.
2. **Find the smallest change.** Open **Try the rates**. Starting at the initial rates, enable only the partial headline group. It is the only single group that reproduces the learned choice. With all five groups updated, the creator estimated a loss of 0.854 for that choice and 0.863 for the control. The lower forecast won.
3. **Inspect the edit.** The crossword, answers and seven other clues stayed the same. Only 1 Down changed. Both clues draw on the same [22 December report](https://allindia.news/news/openai-opens-advanced-ai-models-to-selected-partners-under-voyager/) about VOYAGER.

| Choice | 1 Down · seven letters | Sports | Entertainment | Current affairs |
| --- | --- | --- | --- | --- |
| Fixed | OpenAI opens advanced AI models to selected partners under ___ | Hit | Hit | Hit |
| Learning | OpenAI announced a new programme called ___ | Blank | Blank | Hit |

The original wording follows the headline. The new wording draws on the article. Only the current affairs reader could read that article in full. On the learning board, the sports reader left the slot blank on attempt six and the entertainment reader on attempt five. The sports score moved from six to five, still on target. Entertainment fell from five to four. Current affairs stayed at eight. **The selector preferred the new clue, and the measured result got worse.**

Open **Replay → Inspect guess** on those blanks. Both readers already had **O** in the second position and ranked VOYAGER first. Their evidence scores were 0.301 and 0.284, below the [fixed cutoff](../../solver/reader.py) of 0.35. The current affairs reader matched five clue terms in one sentence, scored 0.658 and answered correctly. The player can therefore leave a plausible answer blank where a person might risk a guess.

In **Trace feedback**, select the entertainment reader’s fourth attempt on 21 December, **PHILLIPS**. Omitting just that hit leaves 6/9, or 66.7%. That restores the fixed clue. Each of the four hits has the same effect. Removing the entertainment reader’s missed **INDIGO** at step seven instead produces a third choice with a different grid. No new score is assigned to that alternative.

The [individual omission check](feedback_audit.md) counted every earlier attempt against every later decision. Five of 240 omissions changed the choice, all for 22 December. This measures a selection rule with the other observations held constant. A genuinely different first day might have changed the later observations too.

## What happened on every day?

Scores are in **sports, entertainment, current affairs** order. Each score below five contributes its shortfall. Each above six contributes its excess. A five or six contributes zero. The last two columns sum that distance across the three readers.

| December | Learning | Fixed | Learning distance | Fixed distance |
| --- | --- | --- | ---: | ---: |
| 21 · shared start | 7, 6, 8 | 7, 6, 8 | 3 | 3 |
| 22 | 5, 4, 8 | 6, 5, 8 | 3 | 2 |
| 23 | 6, 6, 8 | 6, 4, 7 | 2 | 2 |
| 24 | 6, 4, 6 | 8, 6, 7 | 1 | 3 |
| 25 | 5, 4, 6 | 5, 5, 6 | 1 | 0 |
| After the shared start | 7 of 12 in range | 7 of 12 in range | 7 | 7 |

The gain of two words on the 24th exactly offset losses of one each on the 22nd and 25th. Only the fixed creator got all three readers in range at once, on the 25th. Entertainment finished on four three times under learning and once under control. The learner produced 28 blanks against the control’s 20. Five learned plays and two control plays reached the miss limit, all on the last attempt. Nobody missed a chance to try a clue.

The [registered primary measure](../experiment.json) is mean distance. The creator also gives extra weight to the reader farthest from the target. The worst reader each day averaged **1.500** words outside the range under learning and **1.250** under control. Adding half that distance to the mean gives a measured loss of **1.333 vs 1.208**, worse for the learner. That score uses actual play. At selection time the creator has only [forecast distances](policy.md).

## Better predictions can still yield a tie

On the **same 96 attempts** from the learner’s last four puzzles, mean squared error fell from **0.1400** with initial estimates to **0.0984** using only feedback available before each puzzle. This is the [Brier score](policy.md). It grades the hit probabilities for the entries actually tried. The 0.583 distance above measures a different outcome, the number of words outside the desired range per reader. Forecasts can improve without putting the final totals in range. These four dates cannot establish a reliable gain on future news.

| Evidence group | Initial estimate | After five updates | Frozen counts including priors |
| --- | ---: | ---: | ---: |
| Full article · direct | 83.3% | 95.8% | 23 hits, 1 miss |
| Full article · indirect | 66.7% | 89.3% | 25 hits, 3 misses |
| Headline · strong | 66.7% | 92.5% | 37 hits, 3 misses |
| Headline · low | 33.3% | 14.3% | 4 hits, 24 misses |
| Headline · partial | 50.0% | 60.0% | 18 hits, 12 misses |

The fifth update applies only to subsequent dates. The [practice results](scale_registered.md) use earlier news and repeated searches, so they must stay separate from this five-day finding.

## Reproduce the decision

Run `python run.py train` from the repository root to repeat the five updates and controls offline. The [code-written log](../../submission/improvement.md) and [proof receipt](../../data/results/proof-training.json) accompany the [published run](../../data/results/ref-training.json.gz). The proof covers ten boards, 30 isolated reader sessions and 240 attempts, including both plays of the shared opening puzzle for each persona. Run `python -B -m tools.feedback_audit --check` to check the counts and every omission independently.

The clue excerpts adapt the credited AllIndia.news story under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
