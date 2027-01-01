import {
  ArrowDown, ArrowRight, Check, CheckCheck, ChevronLeft, ChevronRight, CircleX, Eye,
  Keyboard, Printer, RotateCcw, StepForward, Trophy, Undo2,
} from "lucide-react";
import { useEffect, useRef, useState, type KeyboardEvent, type ReactNode } from "react";
import type { Game, Replay } from "@/lib/model";
import { href, message, pathFor, post, request, useApp, useData } from "@/lib/local";
import { Board, cells, longId, path, type BoardCell } from "./board";
import { GameModes } from "./challenge";
import { Paper } from "./paper";
import { PuzzleTitle } from "./puzzle";
import { PlayTools } from "./reading";
import { Disclosure, IconButton, Problem, Remote } from "./ui";

type CheckResult = { matches: Record<string, boolean>; complete: boolean };
type Entry = { letters: Record<number, string>; revealed: number[] };
type Position = { slot: string; at: number };
type Snapshot = Entry & Position;
const empty: Entry = { letters: {}, revealed: [] };

function restore(id: string, game: Game): Entry {
  try {
    const saved = JSON.parse(localStorage.getItem(id) || "null");
    if (!saved || saved.board !== JSON.stringify(game) || !Array.isArray(saved.revealed)) return empty;
    const mask = game.mask.join("");
    const letters: Record<number, string> = {};
    for (const [index, c] of Object.entries(saved.letters)) {
      if (mask[Number(index)] === "." && typeof c === "string" && /^[A-Z]$/.test(c)) letters[Number(index)] = c;
    }
    return { letters, revealed: saved.revealed.filter((k: number) => Number.isInteger(k) && letters[k]) };
  } catch { return empty; }
}

function Solve({ game, url, start }: { game: Game; url: string; start: ReactNode }) {
  const { boot, mark } = useApp();
  const storageKey = "john/v1/" + url;
  const { slots } = game;
  const info = cells(slots);
  const [current, set] = useState<Snapshot>(() => ({
    ...restore(storageKey, game), slot: slots[0].id, at: path(slots[0])[0],
  }));
  const { letters, revealed, at, slot } = current;
  const word = slots.find(s => s.id === slot)!;
  const indices = path(word);
  const [stack, push] = useState<Snapshot[]>([]);
  const [notice, warn] = useState("");
  const [pending, wait] = useState(false);
  const [confirm, ask] = useState<"clear" | "word" | "all" | null>(null);
  const [checks, grade] = useState<CheckResult>();
  const [saved, remember] = useState(true);
  const hidden = useRef<HTMLInputElement>(null);
  const entry = (id: string) => path(slots.find(w => w.id === id)!).map(k => letters[k] || "").join("");
  const full = slots.filter(w => entry(w.id).length === w.length);
  const revealedSet = new Set(revealed);
  const matched = new Set<number>();
  const wrong = new Set<number>();
  if (checks) {
    for (const s of full) if (checks.matches[s.id]) path(s).forEach(k => matched.add(k));
  }
  useEffect(() => {
    try {
      if (Object.keys(letters).length) {
        localStorage.setItem(storageKey, JSON.stringify({ board: JSON.stringify(game), letters, revealed }));
      } else localStorage.removeItem(storageKey);
    } catch { queueMicrotask(() => remember(false)); }
  }, [storageKey, game, letters, revealed]);
  function change(next: Snapshot) {
    if (pending) return;
    push(old => [...old.slice(-99), current]);
    grade(undefined); warn(""); ask(null); set(next);
  }
  function activate(next: Position, focus = false) {
    set(old => ({ ...old, ...next }));
    if (focus) hidden.current?.focus({ preventScroll: true });
  }
  function select(id: string, focus = false) {
    const range = path(slots.find(s => s.id === id)!);
    activate({ slot: id, at: range.find(k => !letters[k]) ?? range[0] }, focus);
  }
  function cycle(delta: number, focus = false) {
    const next = (slots.indexOf(word) + delta + slots.length) % slots.length;
    select(slots[next].id, focus);
  }
  function pick(c: BoardCell) {
    const same = c.slots.indexOf(slot);
    const id = c.index === at ? c.slots[(same + 1) % c.slots.length] : same >= 0 ? slot : c.slots[0];
    activate({ slot: id, at: c.index }, true);
  }
  function write(text: string) {
    const chars = Array.from(text.toUpperCase().replace(/[^A-Z]/g, ""));
    if (!chars.length) return;
    const updating = { ...letters };
    const start = chars.length === word.length ? 0 : indices.indexOf(at);
    const positions = indices.slice(start, start + chars.length);
    positions.forEach((i, k) => { updating[i] = chars[k]; });
    const left = indices.slice(start + chars.length);
    const next = left.find(k => !updating[k]) ?? left[0] ?? positions.at(-1)!;
    change({ ...current, letters: updating, at: next });
  }
  function remove(back: boolean) {
    const destination = !letters[at] && back ? indices[Math.max(0, indices.indexOf(at) - 1)] : at;
    const updating = { ...letters };
    delete updating[destination];
    change({ ...current, letters: updating, at: destination });
  }
  function undo() {
    if (!stack.length || pending) return;
    set(stack.at(-1)!); push(stack.slice(0, -1)); grade(undefined); ask(null); warn("");
  }
  function key(e: KeyboardEvent<HTMLElement>) {
    const k = e.key;
    if ((e.ctrlKey || e.metaKey) && !e.altKey && k.toLowerCase() === "z") { e.preventDefault(); undo(); return; }
    if (e.altKey || e.ctrlKey || e.metaKey || k === "Tab") return;
    if (/^[a-z]$/i.test(k)) write(k);
    else if (k === "Backspace" || k === "Delete") remove(k === "Backspace");
    else if (k === "Enter") cycle(e.shiftKey ? -1 : 1, true);
    else if (k === " ") {
      if (info[at].slots.length > 1) pick(info[at]);
      else cycle(1, true);
    } else if (k.startsWith("Arrow")) {
      const delta = ({ ArrowDown: 9, ArrowUp: -9, ArrowLeft: -1, ArrowRight: 1 } as Record<string, number>)[k];
      if (!delta) return;
      const along = delta % 9 === 0 ? "D" : "A";
      const cross = info[at].slots.find(id => id.endsWith(along));
      if (cross && cross !== slot) activate({ slot: cross, at }, true);
      else {
        let next = at + delta;
        while (info[next] && (along === "D" || info[next].r === info[at].r)) {
          if (info[next].slots.length) {
            activate({ slot: info[next].slots.find(id => id.endsWith(along)) || info[next].slots[0], at: next }, true);
            break;
          }
          next += delta;
        }
      }
    } else return;
    e.preventDefault();
  }
  async function check() {
    wait(true); ask(null); warn("");
    try {
      const entries = Object.fromEntries(full.map(s => [s.id, entry(s.id)]));
      grade(await post<CheckResult>(boot, url + "/check", { entries }));
    } catch (e) { warn(message(e)); }
    finally { wait(false); }
  }
  async function apply() {
    if (confirm === "clear") { change({ ...current, ...empty }); return; }
    wait(true); warn("");
    try {
      const trace = await request<Replay>(pathFor(mark));
      const updating = { ...letters };
      const shown = new Set(revealed);
      const side = mark.control ? trace.control : trace;
      if (!side) throw new Error("There is no control for this puzzle.");
      const answers = side.puzzle.grid.join("");
      for (const c of info) {
        if (!c.slots.length || (confirm === "word" && !indices.includes(c.index))) continue;
        if (updating[c.index] !== answers[c.index]) shown.add(c.index);
        updating[c.index] = answers[c.index];
      }
      change({ ...current, letters: updating, revealed: [...shown] });
    } catch (e) { warn(message(e)); }
    finally { wait(false); }
  }
  const correct = checks && Object.values(checks.matches).filter(Boolean).length;
  return <>
    <PuzzleTitle title="Play a puzzle" date={game.date}>
      {start}
      <IconButton label="Print a blank puzzle" icon={Printer} onClick={() => window.print()} />
    </PuzzleTitle>
    <div className="studio solve-mode">
      <div className="board-column solve-board">
        <div className="current-clue">
          <IconButton label="Previous clue" icon={ChevronLeft} onClick={() => cycle(-1, true)} />
          <div aria-live="polite"><strong>{longId(word.id)}</strong> {word.clue} ({word.length})</div>
          <IconButton label="Next clue" icon={ChevronRight} onClick={() => cycle(1, true)} />
        </div>
        <div className="board-anchor">
          <Board info={info} word={slot} letters={letters} bad={wrong} good={matched} revealed={revealedSet} cursor={at}
            description="Crossword grid. Pick a cell and type a letter." onPick={pick} onKey={key} />
          <input ref={hidden} className="board-input" type="text" inputMode="text" autoCapitalize="characters"
            autoCorrect="off" autoComplete="off" spellCheck={false}
            aria-label={`${longId(word.id)}, letter ${indices.indexOf(at) + 1} of ${word.length}. ${word.clue}. ${letters[at] || "Empty"}.`}
            onKeyDown={key} onChange={e => { write(e.target.value); e.target.value = ""; }}
            onPaste={e => { e.preventDefault(); write(e.clipboardData.getData("text/plain")); }} />
        </div>
        <div className="game-tools">
          <button type="button" className="primary" onClick={check} disabled={!full.length || pending}><CheckCheck />Check {full.length || ""}</button>
          <button type="button" className="secondary" disabled={pending} onClick={() => ask("word")}><Eye />Reveal</button>
          <IconButton label="Undo" icon={Undo2} onClick={undo} disabled={!stack.length || pending} />
          <IconButton label="Clear puzzle" icon={RotateCcw} onClick={() => ask("clear")} disabled={!Object.keys(letters).length || pending} />
          <span>{full.length} / 8 filled</span>
        </div>
        {confirm && <div role="group" className="confirm">
          <p>{confirm === "clear" ? "Clear your entries?" : confirm === "word" ? `Reveal ${longId(word.id)}?` : "Reveal the entire solution?"}</p>
          <div className="button-row">
            <button className="small-button" type="button" disabled={pending} onClick={apply}>{confirm === "clear" ? "Clear" : confirm === "word" ? "Reveal entry" : "Reveal all"}</button>
            {confirm === "word" && <button type="button" className="text-action" onClick={() => ask("all")} disabled={pending}>Whole grid</button>}
            <button type="button" className="text-action" onClick={() => ask(null)} disabled={pending}>Cancel</button>
          </div>
        </div>}
        {checks && <div className={checks.complete ? "win" : "checked"} role="status">
          {checks.complete ? <><Trophy />{revealed.length ? "Grid complete with reveals." : "All eight entries correct!"}</> :
            <>{correct} of {full.length} filled entries correct. See the marks beside each clue.</>}
        </div>}
        {notice && <Problem>{notice}</Problem>}
        {!saved && <p className="quiet">Your browser blocked local saves. Keep this page open to continue playing.</p>}
      </div>
      <PlayTools url={url} word={word} returnToBoard={() => {
        hidden.current?.closest(".solve-board")?.scrollIntoView({ block: "start" });
        hidden.current?.focus({ preventScroll: true });
      }}>
      <div className="clues">
        {(["across", "down"] as const).map(direction => <div key={direction}>
          <h2>{direction === "across" ? <ArrowRight /> : <ArrowDown />}{direction}</h2>
          {slots.filter(s => s.direction === direction).map(s => {
            const match = checks?.matches[s.id];
            return <button className="clue-row" key={s.id} onClick={() => select(s.id, true)} aria-pressed={s.id === slot}>
              <strong>{s.id.slice(0, -1)}</strong><span>{s.clue} <small>({s.length})</small></span>
              {match === true ? <Check className="right" aria-label="Correct" /> : match === false ? <CircleX className="wrong" aria-label="Incorrect" /> : null}
            </button>;
          })}
        </div>)}
        <p className="quiet"><Keyboard /> Select a cell and type. Select a crossing twice to switch direction.</p>
        <Disclosure title="Keyboard and saves">
          <p>Arrow keys move through the grid. Space switches direction at a crossing. Enter moves to the next clue. Backspace erases. Use Ctrl or Cmd + Z to undo. Tab leaves the grid.</p>
          <p>Entries are saved in this browser at the current local address. Checking sends filled answers only to the local referee. Reveals are marked in blue.</p>
        </Disclosure>
        <a href={href("replay", mark)} className="text-action"><StepForward />Watch the readers solve this grid</a>
      </div>
      </PlayTools>
    </div>
    <Paper game={game} mark={mark} />
  </>;
}
export function PlayView() {
  const { mark } = useApp();
  const url = `/api/play/${mark.run}/${mark.position}` + (mark.control ? "/control" : "");
  const value = useData<Game>(url);
  return <Remote value={value}>{game => <GameModes key={url} game={game} url={url}>
    {start => <Solve game={game} url={url} start={start} />}
  </GameModes>}</Remote>;
}
