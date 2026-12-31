# John Crossword

A plan for a news crossword creator that learns from three readers. One puzzle each day, eight connected answers in a 9×9 grid. The aim is for **each** reader to solve five or six.

**Stage · Research and planning.** The starter checker runs. The engine, training log and three final puzzles have yet to be built. The experiments here use archived news for feasibility and invented outcomes for sensitivity testing.

## The idea

Make the word accessible to everyone and vary the fact that points to it. For example, two clues can lead to the same cricket team. One mentions a score in the headline. The other refers to the lead at a particular ground, a detail a sports reader can find in the full report. Both must be fair. All three readers get the same chosen clue.

The creator learns four success rates from committed guesses. A fixed player reads only the news its persona is entitled to see. An independent referee scores every move. To tell whether learning helps, compare the creator with its original settings on the **same daily candidate pools**.

## Start here

| If you want to… | Read |
| --- | --- |
| Understand the proposal and rejected approaches | [Design decision](docs/design.md) |
| Start implementation or resume after a break | [Build sequence and acceptance tests](docs/build-plan.md) · [Draft experiment settings](docs/experiment.json) |
| Check the exact deliverables or format | [Assignment and checker audit](docs/contract.md) · [Starter materials](init/) |
| Recover what was done and why | [Chronological research log](docs/log.md) |

## Evidence behind the plan

| Question | Investigation |
| --- | --- |
| Can we get enough dated, full-text news? | [Three archive probes, a clue example and source checks](docs/research/news.md) |
| How far should we scale development? | [Ten editions, historical corpus screening and a 500-rehearsal proposal](docs/research/scale.md) |
| Can eight news words fit without generic filler? | [Construction papers, patent claims, projects and two fallback strategies](docs/research/construction.md) |
| What can a blind player legitimately know? | [Solver research, clue rubric and worked two-story example](docs/research/player-and-clues.md) |
| How does a play change the next choice? | [Four rates, early stopping, a numerical example and matched controls](docs/research/learning.md) |
| When would the method fail? | [Six synthetic stress tests with reproducible inputs](docs/research/stress-test.md) |
| What makes a puzzle worth playing? | [Editorial guides, product examples, five video transcripts and model options](docs/research/practice.md) |

The first planning assumption is a **3 January 2027 IST** submission. Reserve 28 and 29 December plus 2 January for the untouched final run. The mandatory date follows the actual send date. Start with the 18–20 December pilot. The [scale proposal](docs/research/scale.md) uses 11–20 December for broader development.

To check the original fictional example from the repository root, run `python init/check_puzzle.py init/sample_puzzle.json`. A pass verifies only the supplied structural checks. No learning result has been established.
