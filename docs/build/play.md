# Play with the reader’s news

Open **Play**, pick a date and choose **Reader’s news** beside the grid. Enter a name or a few clue words, then switch readers. A sentence about a player’s record may be visible in Sports and disappear in Entertainment. A headline stays available to all three.

On a paired run, **Learning** and **Control** let you play either creator’s choice from the same pool. The selected version follows you between Replay and Play. Each has its own clues, reader checks and saved personal game. The control version adds `/control` after the position in the local address and each play request. Its reader input is checked against that control’s own saved hash. Practice singles and the three final puzzles have one version.

## Try to beat a reader

Choose **Reader challenge** and a reader. The news panel stays with that reader for the whole round. Pick any untried clue on the board or list, type the entire answer and press **Enter**. A correct guess locks the letters and resets the streak. **Blank** counts as a miss after confirmation. **Esc** cancels it. Sports stops after three consecutive misses, Entertainment after four and Current affairs after six. Using all eight attempts ends the challenge too.

At the finish, check the guesses side by side. Select a row to see the clue or switch between **Yours** and the reader’s grid to see the confirmed crossings. **Watch replay** opens that reader’s actual sequence. **Change reader** starts or resumes the other reader’s attempt on this board. **Reset** affects only this reader on this puzzle in the current tab.

The tab remembers submitted attempts in session storage. Each turn sends the ordered attempts to the local `/challenge` endpoint. The referee starts from an empty grid, reconstructs all the hits and checks the stopping rule. It returns the reader’s recorded guesses only when the human round ends. These personal attempts have no effect on scores, the benchmark log or the trained creator. This is an exercise on a machine that already holds the solutions. You can always spoil it by opening a replay elsewhere.

## What the page receives

1. `GET /api/play/{run}/{position}` returns the date, the mask and eight numbered slots with clues and lengths.
2. Opening the news panel requests `GET /api/play/{run}/{position}/reading?reader=sports_fan`, or the corresponding entertainment or current affairs key. The local server resolves the saved decision, reads exactly the article IDs in that run’s dated manifest and applies the [same projection](../../solver/referee.py) as for a simulated reader.
3. The server hashes the resulting mask, slots and reading. It refuses any difference from the input seen during play. The browser receives the recorded hash and an alphabetized list of titles, each with a body only where permitted. This includes unrelated reports and respects the selected reading budget.
4. Search stays in the browser. It ignores case and accents, and requires every entered word fragment to occur somewhere in the permitted text of one story. Full text only limits results to stories this reader could read in full. Expand a result to see each highlighted match.
5. **Check** submits only complete guesses to the local referee and returns one Boolean per submitted entry. **Reveal** requests the replay, which includes the solution. Opening the separate Replay or News sections can also spoil the puzzle. This is a way to try the clues, with the whole application under the user’s control.

## Free play

The entries are stored by puzzle and local address in this browser. Word and grid reveals mark the changed letters. **Undo** reverses recent edits. **Clear puzzle** asks before clearing the saved board. The print layout contains only a numbered empty grid and the eight clues.

A person can revisit clues, consult different readers’ news, use outside knowledge or stop at any time. These choices do not count as reader plays or update any rate. Only the isolated players and the referee generate the formal records. A person completing this page would give a different kind of evidence about clarity and enjoyment.

## Replaying the submitted attempts as a challenge

The [browser check](../../web/tests/challenge-reproduction.spec.ts) reads the published guesses with a separate test client. It opens each final puzzle in Play, checks that the picker hides the scores, selects each of the three readers and enters their recorded guesses in order. Before the last turn it checks that the comparison stays hidden. At the end it compares the sequence of hits, score and stop flag with the published play. It also checks that the playing tab never requests a solution or run report. On a checkout with only training results the same test uses the five training boards.

This exercises the interactive referee and interface. The inputs are saved guesses, so it adds no new reader sessions to the experiment.
