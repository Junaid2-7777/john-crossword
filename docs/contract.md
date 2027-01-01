# What the engine must do

The [assignment](../init/dubdub%20AI%20intern%20assignment%20-%20crossword%20engine.pdf) defines behavior. The [email](../init/gmail.txt) supplies the deadline and prioritizes learning and engineering choices over presentation. The [complete sample](../init/sample_puzzle.json) and [checker](../init/check_puzzle.py) specify the wire format. Keep these four files unchanged. The PDF's example omits records on purpose.

## Acceptance map

| Source | Requirement | Evidence to retain |
| --- | --- | --- |
| p. 1 | One day's real news per 9×9 puzzle. Exactly eight connected words. Every clue and answer grounded in that news | Date-verified article evidence for each entry, grid reconstructed from the JSON, connected crossing graph |
| p. 1 | Three personas play **the same** puzzle. The player never sees solutions, changes, or remembers earlier puzzles | One masked puzzle hash shared across personas. Separate fresh processes, fixed policy hash, separate restricted reading bundles, raw attempt streams |
| pp. 1–2 | Each should get **5 or 6 of 8**. Learn from play alone over **five distinct days**. One command with no manual changes between rounds | Before/after creator state and explanation per round, including the fifth. Frozen config, player and code hashes. Report misses of the target honestly |
| p. 2 | Final creator on **three unseen days**, including the day before actual submission | Split manifest, frozen post-round-five state for all three, no preview, no selection after play and no learning on finals |
| p. 2 | Show how the system works, why those tools, real improvement and enjoyable puzzles | Matched comparison, one trace from evidence to change to next decision, AI readability checks and a mode for people to try the puzzles. No human playtest is claimed. |
| pp. 2–4 | Submit repo and run instructions, three checked JSONs with plays, code-written improvement log, one page | Delivery checklist below. The checker is a required gate |

| Persona key | Reads full articles on | Everything else | Stops on consecutive misses |
| --- | --- | --- | --- |
| `sports_fan` | Cricket, football and other sports | Headlines | 3 |
| `entertainment_fan` | Films, music and celebrities | Headlines | 4 |
| `current_affairs_fan` | Politics, business and tech | Headlines | 6 |

The audience rule applies to **all available news**, including stories outside the puzzle. `other` is headline-only for everyone. Specialization changes access to news. Do not inject artificial errors, cap wins at six, or let the player know the target.

## Wire contract

- UTF-8 JSON object. `puzzle_id` must be `final-1`, `final-2` or `final-3` for the corresponding deliverable. `news_date` is a calendar date in `YYYY-MM-DD`. `grid` contains exactly nine strings of nine ASCII uppercase letters or `#` (blocked).
- `words` contains eight unique IDs and eight distinct answers. Each record has `id`, `direction` (`across` or `down`), `row`, `col` (one-based), `answer` (3–9 A–Z), `clue`, `topic` (`sports`, `entertainment`, `current_affairs`, `other`) and `source` with `title`, `url`, `published_date` equal in date to `news_date`. Exclude substrings matching the whole answer after lowercasing and removing all non-[a-z] clue characters, even across word boundaries.
- Scan cells top-to-bottom, left-to-right. At each letter after an edge/block with a following letter, number that **cell** once. Give both starts there the same number with A/D suffix. Every maximal horizontal or vertical run of length ≥2 must appear exactly. Since entries need ≥3 letters, any two-letter run fails. Check every open cell is covered and there is one orthogonally connected component. Symmetry, a fully checked American grid and a fixed topic ratio are absent from the requirements.
- `plays` has exactly one record per persona with `persona`, ordered `attempts` of `{word, guess}`, Boolean `gave_up`, integer `words_solved`. Word references use the ID. A blank guess `""` counts as a miss. Exact matches reset the streak and count distinct solved IDs. Stop immediately at the threshold, even on the last attempt. A player can solve five **and** give up. Merge the private solution and traces only after play.

## Starter audit

`python init/check_puzzle.py init/sample_puzzle.json` returned PASS on the original file. Its eight words occupy 39 cells and share seven crossings. Topics are 2 sports, 4 entertainment and 2 current affairs. In table order the personas score 5, 6, 5 and only the sports fan gives up. The three final misses after five hits illustrate why a give-up flag alone is a poor objective. The sample is fictional, including its links. Its scores are neither a baseline nor training data.

Independent in-memory mutations of the sample were passed to `check()` with the rest of each record unchanged unless noted.

| Probe | Observed | Gate to add |
| --- | --- | --- |
| Shorten row one, change a source date, spell the answer as `Tr-ail Er`, or append an attempt after the sports stop | Each failed separately | Preserve these regression tests |
| Set all plays to zero attempts, zero solved and no give-up | Passed | Require exhaustion or actual threshold and exact trace replay |
| Repeat an already correct guess just after the hit | Passed | Enforce the declared attempt policy |
| Empty clue, arbitrary nonempty puzzle ID, or source with only `url="http"` and matching date | Each passed separately | Validate semantics, exact final IDs, URL and evidence |

The checker cannot establish that the date is truthful, the player is isolated, the puzzle is enjoyable, or that learning occurred. Its format check uses Python's ISO parser and a URL prefix. Use stricter internal checks, then run the unmodified script as a separate process.

## Decisions the brief leaves open

Use a single attempt per entry and allow strategic deferral before an attempt, as in the complete sample. Treat hits as confirmed by a separate referee. Only that player's own confirmed letters can help at crossings. State this assumption in the one-pager. A stricter feedback-free variant can use tentative own guesses with the referee silently enforcing termination. The contract gives no model mandate, budget, prescribed news geography, exact learning algorithm, quantitative pass threshold across days or permission to tune on test days.

## Delivery boundary

**Actual date choice.** The [two inventories](build/release.md) triggered the registered backup. The last news day is 1 January and the corresponding submission date is **2 January 2027 IST**. The date rules below describe the original options.

For a Sunday 3 January 2027 send, the local email deadline is 23:59 IST (18:29 UTC) and Saturday 2 January is mandatory. The email omits the year. The surrounding dates and weekday support 2027. Use the actual preceding day if sending earlier. Never relabel articles. Use the application address, recipient from p. 2, and exact subject `Crossword Assignment - Your Full Name` with the applicant's full name substituted. No email is authorized by this research task.

The single page must cover choices **and rejected alternatives**, what changed, whether the evidence supports improvement and how the player differs from a human. Include the repo link at a reproducible revision, run steps, all three JSONs and the five-entry code-written log. Verify each file with the original checker before sending.
