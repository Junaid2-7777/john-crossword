# Play with the reader’s news

Open **Play**, pick a date and choose **Reader’s news** beside the grid. On a phone the reading panel sits below the grid. The clue at the top returns to the active square. Enter a name or a few clue words, then switch readers. A sentence about a player’s record may be visible in Sports and disappear in Entertainment. A headline stays available to all three.

## What the page receives

1. `GET /api/play/{run}/{position}` returns the date, the mask and eight numbered slots with clues and lengths.
2. Opening the news panel requests `GET /api/play/{run}/{position}/reading?reader=sports_fan`, or the corresponding entertainment or current affairs key. The local server resolves the saved decision, reads exactly the article IDs in that run’s dated manifest and applies the [same projection](../../solver/referee.py) as for a simulated reader.
3. The server hashes the resulting mask, slots and reading. It refuses any difference from the input seen during play. The browser receives the recorded hash and an alphabetized list of titles, each with a body only where permitted. This includes unrelated reports and respects the selected reading budget.
4. Search stays in the browser. It ignores case and accents, and requires every entered word fragment to occur somewhere in the permitted text of one story. Full text only limits results to stories this reader could read in full. Expand a result to see each highlighted match.
5. **Check** submits only complete guesses to the local referee and returns one Boolean per submitted entry. **Reveal** requests the replay, which includes the solution. Opening the separate Replay or News sections can also spoil the puzzle. This is a way to try the clues, with the whole application under the user’s control.

## How personal play differs

The entries are stored by puzzle and local address in this browser. Word and grid reveals mark the changed letters. **Undo** reverses recent edits. **Clear puzzle** asks before clearing the saved board. The print layout contains only a numbered empty grid and the eight clues.

A person can revisit clues, consult different readers’ news, use outside knowledge or stop at any time. These choices do not count as reader plays or update any rate. Only the isolated players and the referee generate the formal records. A person completing this page would give a different kind of evidence about clarity and enjoyment.
