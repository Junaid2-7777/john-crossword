# Replay a decision

Open a completed five-day benchmark or training run and choose round 2, 3, 4 or 5. Select **Try the rates** in Replay or Learning. The initial and learned presets must recover the two original puzzle choices, including their stored forecasts and sample fingerprints.

Each switch answers one question. Holding the date, news, search, eligible layouts, sample and ranking rule fixed, which puzzle would the creator choose with this group’s previous observations included?

- The first control starts at the initial counts. The learned preset uses only observations **before** this round. The numbers beside the switches show prior rounds’ actual hits and misses. Smoothing counts enter both rates, so a group with no observations retains its starting value.
- Five groups give 32 combinations. The [explorer](../../engine/decision.py) calls the actual selector for every subset. It does not use the reader outcome on this board to rank a choice. Some subsets can give the same board. A smaller subset can be enough to reproduce the chosen board, and several different subsets can tie for smallest.
- A forecast estimates the number of correct words out of eight for each reader. The two original choices have recorded scores. The [full-reading practice study](rate_plan.md) also saves scores for other choices after playing every combination. Only matching, verified measurements appear here. Other unplayed choices carry forecasts alone. Toggling a switch cannot write new results or change the next round.
- In this panel, lime cells belong to new or reworded answers relative to the control. Expand the eight clues for text descriptions of those changes.

The evidence concerns this particular search and the choice it produced. The smallest reproducing set does not establish a uniquely important rate, and forecasts are estimates. The experiment never runs on held-back dates or during an active session.

## Trace one guess

In **Learning**, choose **Trace feedback** after round one of a completed trial. Keep the scoring day fixed. Move the slider back to **Start** for the control puzzle. Each step forward uses one more completed round of feedback. The last step must recover the stored learning choice.

The five lines show how the estimates changed. In the grid of recorded attempts, choose a reader and step to see the original clue, guess and hit or miss. Arrow keys move through attempts. Use the replay link to return to that exact guess. The remaining slots after an early stop contribute nothing.

Leaving out that observation decreases just one count by one. The [engine](../../engine/feedback.py) asks the selector which puzzle it would choose with the changed rate, using the exact same options. All other guesses stay fixed. This deliberately answers a narrower question than replaying an alternate history. Another hit in the same group has exactly the same effect as any other hit there. A skipped slot can never be removed as a miss.

Download **Feedback JSON** for the checkpoint counts, observations, alternative choices and forecasts. All displayed scores in this view come from an exact match with the saved learning or control puzzle. The [training check](feedback_plan.md) defines which omissions count and which dates are out of scope.

## Checks

`python -B -m unittest tests.test_decision` uses invented articles to compare each subset with an independent call to the selector, check a rotated search, verify endpoints, reject mismatched inputs and protect the saved journal. The [browser test](../../web/tests/workflow.spec.ts) pauses a real practice run, saves it, resumes the same ID and compares the grid, scores, forecasts and counters with the Python output.

`python -B -m unittest tests.test_feedback` checks every omission on an invented trial. A separate pass through the original attempts rebuilds the counts from scratch while leaving out each one in turn. It must agree with grouping equivalent hits and misses.
