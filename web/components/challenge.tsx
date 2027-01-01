import {
  ArrowLeft, Check, ChevronRight, CircleCheck, CircleX, Flag, LockKeyhole,
  Minus, RotateCcw, Send, SkipForward, StepForward, Swords,
} from "lucide-react";
import { useEffect, useRef, useState, type ReactNode } from "react";
import { createPortal } from "react-dom";
import { href, message, PERSON, post, useApp } from "@/lib/local";
import { PEOPLE, type BlankSlot, type Game, type Person } from "@/lib/model";
import { Board, cells, directionFocus, longId, path, type BoardCell } from "./board";
import { PuzzleTitle } from "./puzzle";
import { PlayTools } from "./reading";
import { Disclosure, Drawer, Problem, ReaderIcon } from "./ui";

type Entry = { word: string; guess: string };
type Move = Entry & { hit: boolean };
type Side = { solved: number; gave_up: boolean; attempts: Move[] };
export type ChallengeResult = Side & {
  complete: boolean; limit: number; streak: number; comparison: Side | null;
};
type Props = { game: Game; url: string };
type Session = Props & { person: Person; leave: () => void; changeReader: () => void };

const storeKey = (url: string, person?: Person) => `john.challenge.1:${url}:${person ?? "current"}`;
function restore({ game, url }: Props, person: Person): Entry[] {
  try {
    const saved = JSON.parse(sessionStorage.getItem(storeKey(url, person)) || "null");
    if (saved?.board !== JSON.stringify(game) || !Array.isArray(saved.attempts) ||
        saved.attempts.length > game.slots.length) return [];
    return saved.attempts.map(({ word, guess }: Entry) => {
      const slot = game.slots.find(w => w.id === word);
      if (!slot || typeof guess !== "string" || !/^[A-Z]*$/.test(guess) ||
          (guess && guess.length !== slot.length)) throw new Error("Unknown entry");
      return { word, guess };
    });
  } catch { return []; }
}
function save({ game, url }: Props, person: Person, attempts: Move[]) {
  try {
    sessionStorage.setItem(storeKey(url, person), JSON.stringify({
      board: JSON.stringify(game), attempts: attempts.map(({ word, guess }) => ({ word, guess })),
    }));
    return true;
  } catch { return false; }
}

export function GameModes({ game, url, children }: Props & { children: (start: ReactNode) => ReactNode }) {
  const { boot } = useApp();
  const [open, setOpen] = useState(false);
  const [person, select] = useState<Person | null>(() => {
    try {
      const last = sessionStorage.getItem(storeKey(url));
      return PEOPLE.find(p => p === last) ?? null;
    } catch { return null; }
  });
  function switchTo(next: Person | null) {
    setOpen(false);
    select(next);
    try {
      if (next) sessionStorage.setItem(storeKey(url), next);
      else sessionStorage.removeItem(storeKey(url));
    } catch { /* The current game can continue in memory. */ }
  }
  if (person) return <Challenge game={game} url={url} person={person} leave={() => switchTo(null)}
    changeReader={() => { switchTo(null); setOpen(true); }} />;
  return <>
    {children(<button className="secondary open-challenge" type="button" aria-haspopup="dialog"
      onClick={() => setOpen(true)}><Swords />Reader challenge</button>)}
    {open && createPortal(<Drawer title="Reader challenge" close={() => setOpen(false)}>
      <section className="challenge-intro">
        <h3>Can you outsolve a reader?</h3>
        <p>Pick a reader and use the same news. You get one attempt per clue, in any order.
          A hit keeps the letters and resets the miss count. A blank counts as a miss.</p>
        <div className="challenge-choices">
          {PEOPLE.map(who => {
            const total = restore({ game, url }, who).length;
            return <button className={who} type="button" key={who} onClick={() => switchTo(who)}>
              <ReaderIcon who={who} />
              <span><b><span className="sr-only">Play as </span>{PERSON[who].name}</b>
                <small>{PERSON[who].reads}</small>
                <span>Stops after {boot.rules.limits[who]} consecutive misses</span></span>
              {total > 0 && <small>{total} / 8 tried</small>}<ChevronRight />
            </button>;
          })}
        </div>
        <p className="quiet">Everyone sees all headlines and full stories in their own subject.
          Your entries stay in this tab. They never update the creator.</p>
      </section>
    </Drawer>, document.body)}
  </>;
}

function confirmed(slots: BlankSlot[], moves: Move[]) {
  const letters: Record<number, string> = {};
  for (const move of moves) {
    if (!move.hit) continue;
    const word = slots.find(s => s.id === move.word)!;
    path(word).forEach((at, i) => { letters[at] = move.guess[i]; });
  }
  return letters;
}
function Guess({ move }: { move?: Move }) {
  if (!move) return <span className="quiet"><Minus />Untried</span>;
  return <span className={move.hit ? "right" : "wrong"}>
    {move.hit ? <CircleCheck aria-label="Correct" /> : <CircleX aria-label="Miss" />}{move.guess || "Blank"}
  </span>;
}

function Comparison({ result, person, slots, active, select, restart, changeReader }: {
  result: ChallengeResult; person: Person; slots: BlankSlot[]; active: string;
  select: (slot: string) => void; restart: () => void; changeReader: () => void;
}) {
  const { mark } = useApp();
  const other = result.comparison!;
  const ordered = [...result.attempts.map(m => m.word), ...slots.map(s => s.id)
    .filter(id => !result.attempts.some(m => m.word === id))];
  return <section className="challenge-review">
    <h2><Flag />Challenge complete</h2>
    <div className="duel" role="status">
      <div><span>You</span><b>{result.solved} <small>/ 8</small></b></div>
      <div className={person}><span><ReaderIcon who={person} />{PERSON[person].name}</span>
        <b>{other.solved} <small>/ 8</small></b></div>
    </div>
    <p>{result.gave_up ? `You reached ${result.limit} misses in a row.` : "You tried every clue."}
      {" "}The reader {other.gave_up ? "reached the miss limit" : "tried every clue"}.
    </p>
    <div className="duel-table">
      <div><span>Clue</span><span>You</span><span>Reader</span></div>
      {ordered.map(id => <button key={id} type="button" aria-pressed={active === id} onClick={() => select(id)}>
        <b>{id}</b><Guess move={result.attempts.find(m => m.word === id)} />
        <Guess move={other.attempts.find(m => m.word === id)} />
      </button>)}
    </div>
    <div className="button-row">
        <a className="primary" href={href("replay", mark) + "/" + person}><StepForward />Watch replay</a>
        <button className="secondary" type="button" onClick={changeReader}><Swords />Change reader</button>
      <button type="button" className="text-action" onClick={restart}><RotateCcw />Reset</button>
    </div>
  </section>;
}

function Challenge({ game, url, person, leave, changeReader }: Session) {
  const { boot } = useApp();
  const { slots } = game;
  const [result, update] = useState<ChallengeResult>();
  const [drafts, write] = useState<Record<string, string>>({});
  const [slot, select] = useState(slots[0].id);
  const [pending, wait] = useState(false);
  const [problem, warn] = useState("");
  const [persist, saved] = useState(true);
  const [showReader, setReader] = useState(false);
  const [retry, tryAgain] = useState(0);
  const [ask, confirm] = useState<"blank" | "clear" | null>(null);
  const input = useRef<HTMLInputElement>(null);
  const question = useRef<HTMLDivElement>(null);
  const endpoint = url + "/challenge";
  const moves = result?.attempts ?? [];
  const tried = (id: string) => moves.find(m => m.word === id);
  const word = slots.find(s => s.id === slot)!;
  const guess = drafts[slot] ?? "";
  const fixed = confirmed(slots, showReader && result?.comparison ? result.comparison.attempts : moves);
  const letters = { ...fixed };
  const indices = path(word);
  const info = cells(slots);
  const conflict = indices.findIndex((id, i) => fixed[id] && guess[i] && guess[i] !== fixed[id]);
  const last = moves.at(-1);
  const done = !!result?.complete;
  const ready = !pending && !!result && !done;
  if (!done) indices.forEach((id, i) => {
    if (guess[i] && !fixed[id]) letters[id] = guess[i];
  });
  useEffect(() => {
    if (ask) {
      question.current?.scrollIntoView({ block: "nearest" });
      question.current?.querySelector("button")?.focus({ preventScroll: true });
    }
  }, [ask]);
  function cancel() {
    confirm(null);
    requestAnimationFrame(() => input.current?.focus({ preventScroll: true }));
  }
  useEffect(() => {
    let here = true;
    const attempts = restore({ game, url }, person);
    post<ChallengeResult>(boot, endpoint, { persona: person, attempts }).then(data => {
      if (!here) return;
      warn("");
      update(data);
      const next = slots.find(s => !data.attempts.some(m => m.word === s.id));
      select((!data.complete && next?.id) || data.attempts.at(-1)?.word || slots[0].id);
      if (!data.complete) requestAnimationFrame(() => input.current?.focus({ preventScroll: true }));
    }).catch(err => { if (here) warn(message(err)); });
    return () => { here = false; };
  }, [boot, endpoint, game, person, retry, slots, url]);
  function pick(id: string, focus = false) {
    if (!result || pending || (!done && tried(id))) return;
    confirm(null);
    select(id);
    if (!done && focus) requestAnimationFrame(() => input.current?.focus({ preventScroll: true }));
  }
  function chooseCell(cell: BoardCell) {
    const options = cell.slots.filter(id => done || !tried(id));
    if (options.length) pick(options[(options.indexOf(slot) + 1) % options.length], true);
  }
  async function submit(mode: "guess" | "blank" | "clear") {
    if (pending || (mode !== "clear" && !ready) ||
        (mode === "guess" && (guess.length !== word.length || conflict !== -1))) return;
    wait(true); warn(""); confirm(null);
    const attempts = mode === "clear" ? [] : [
      ...moves.map(m => ({ word: m.word, guess: m.guess })),
      { word: slot, guess: mode === "blank" ? "" : guess },
    ];
    try {
      const data = await post<ChallengeResult>(boot, endpoint, { persona: person, attempts });
      update(data);
      saved(save({ game, url }, person, data.attempts));
      if (mode === "clear") { write({}); setReader(false); }
      const start = mode === "clear" ? 0 : slots.indexOf(word) + 1;
      const next = [...slots.slice(start), ...slots.slice(0, start)]
        .find(s => !data.attempts.some(m => m.word === s.id));
      if (!data.complete && next) {
        select(next.id);
        requestAnimationFrame(() => input.current?.focus({ preventScroll: true }));
      }
    } catch (error) { warn(message(error)); }
    finally { wait(false); }
  }
  const lastLabel = last && `${last.word} · ${last.guess || "Blank"} · ${last.hit ? "Correct" : "Miss"}`;
  const limit = boot.rules.limits[person];
  return <>
    <PuzzleTitle title="Reader challenge" date={game.date}>
      <button className="secondary" type="button" onClick={leave} disabled={pending}><ArrowLeft />Free play</button>
    </PuzzleTitle>
    <div className="studio contest">
      <div className="board-column solve-board">
        {done ? <div className="between contest-head">
          <h2>Confirmed letters</h2>
          <div className="segment" role="group" aria-label="Letters to show">
            <button type="button" aria-pressed={!showReader} onClick={() => setReader(false)}>Yours</button>
            <button type="button" aria-pressed={showReader} onClick={() => setReader(true)}>
              <ReaderIcon who={person} />{PERSON[person].label}</button>
          </div>
        </div> : <div className="contest-head">
          <h2><ReaderIcon who={person} />{PERSON[person].name}</h2>
          <span><b>{result?.solved ?? 0}</b> / 8 solved</span>
          <span className="streak">{result?.streak ?? 0} / {limit} misses
            <span aria-hidden="true">{Array.from({ length: limit }, (_, i) =>
              <i className={i < (result?.streak ?? 0) ? "spent" : ""} key={i} />)}</span>
          </span>
        </div>}
        <Board info={info} word={slot} letters={letters} good={new Set(Object.keys(fixed).map(Number))}
          onPick={chooseCell} onKey={e => directionFocus(e, info, chooseCell)}
          description={done ? "Reader challenge grid. Select an entry to see its clue." :
            "Reader challenge grid. Select a clue to enter a guess."} />
        <div className="contest-clue" id="contest-clue" aria-live="polite">
          <strong>{longId(slot)}</strong> {word.clue} <span>({word.length})</span>
        </div>
        {!done && !ask && <form className="contest-entry" onSubmit={e => { e.preventDefault(); void submit("guess"); }}>
          <label><span className="sr-only">Your guess for {longId(slot)}</span>
            <input ref={input} value={guess} disabled={!ready} aria-invalid={conflict >= 0}
              aria-describedby="contest-clue contest-result"
              autoCapitalize="characters" spellCheck={false} autoComplete="off" autoCorrect="off"
              onChange={e => {
                confirm(null);
                write({ ...drafts, [slot]: e.target.value.toUpperCase().replace(/[^A-Z]/g, "").slice(0, word.length) });
              }} />
            <span>{guess.length}/{word.length}</span>
          </label>
          <button className="primary" type="submit" disabled={!ready || guess.length !== word.length || conflict >= 0}>
            <Send />Submit</button>
          <button className="secondary" type="button" disabled={!ready} onClick={() => confirm("blank")}>
            <SkipForward />Blank</button>
        </form>}
        {ask && <div role="group" className="confirm" ref={question} aria-labelledby="contest-question"
          onKeyDown={e => { if (e.key === "Escape") cancel(); }}>
          <p id="contest-question">{ask === "clear" ? "Clear this reader’s challenge in this tab?" : "Submit a blank and count one miss?"}</p>
          <div className="button-row">
            <button className="small-button" type="button" onClick={() => void submit(ask)}>
              {ask === "clear" ? "Start over" : "Count a miss"}</button>
            <button type="button" className="text-action" onClick={cancel}>Cancel</button>
          </div>
        </div>}
        {!ask && !done && <p role="status" id="contest-result" className="contest-result">
          {conflict >= 0 ? `Letter ${conflict + 1} must be ${fixed[indices[conflict]]} from a crossing.` :
            lastLabel ? <span className={last?.hit ? "right" : "wrong"}>
              {last?.hit ? <CircleCheck /> : <CircleX />}{lastLabel}</span> :
              "Type the full answer, including crossings."}
        </p>}
        {problem && <Problem retry={!result ? () => tryAgain(n => n + 1) : undefined}>{problem}</Problem>}
        {problem && !result && !ask && !pending && <button type="button" className="text-action"
          onClick={() => confirm("clear")}><RotateCcw />Reset challenge</button>}
        {!persist && <p className="quiet">Your browser blocked saves. Keep this puzzle open.</p>}
      </div>
      {done && result ? <Comparison result={result} person={person} slots={slots} active={slot}
        select={id => pick(id)} restart={() => confirm("clear")} changeReader={changeReader} /> :
        <PlayTools url={url} word={word} fixedReader={person} returnToBoard={() => input.current?.focus()}>
          <section className="challenge-clues">
            <div className="between"><h2>Choose a clue</h2><span className="quiet">{8 - moves.length} left</span></div>
            {slots.map(s => {
              const move = tried(s.id);
              return <button type="button" key={s.id} disabled={!!move || !ready}
                className="clue-row" aria-pressed={s.id === slot} onClick={() => pick(s.id, true)}>
                <strong>{s.id}</strong><span>{s.clue} <small>({s.length})</small>
                  {move && <small> · {move.guess || "Blank"}</small>}</span>
                {move && (move.hit ? <Check className="right" aria-label="Correct" /> : <CircleX className="wrong" aria-label="Miss" />)}
              </button>;
            })}
            <p className="quiet"><LockKeyhole />One attempt per clue. A hit resets the streak.</p>
            <Disclosure title="Rules and privacy">
              <p>Choose any clue. Only correct guesses lock letters. A blank is a miss.
                The challenge ends after {limit} consecutive misses or eight attempts.</p>
              <p>Use the same {PERSON[person].label.toLowerCase()} reading as the agent.
                The local referee checks each attempt. This tab remembers your submitted guesses.
                Personal play never enters training or the benchmark log.</p>
              <button className="text-action" type="button" disabled={pending || !result} onClick={() => confirm("clear")}>
                <RotateCcw />Reset challenge</button>
            </Disclosure>
          </section>
        </PlayTools>}
    </div>
  </>;
}
