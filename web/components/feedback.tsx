import {
  ArrowRight, ArrowUpRight, Check, Circle, Download, GitBranch, Minus, RotateCcw, Split, X,
} from "lucide-react";
import { useState, type KeyboardEvent } from "react";
import { createPortal } from "react-dom";
import { CELL, href, n, pathFor, pct, PERSON, useApp, useData, when } from "@/lib/local";
import { CELLS, PEOPLE, type Cell, type Person, type Policy, type Replay } from "@/lib/model";
import { longId } from "./board";
import { ChoiceClues, ChoicePreview, compareChoice, type Decision } from "./decision";
import { Slider } from "./range";
import { Disclosure, Drawer, Fingerprint, ReaderIcon, Remote } from "./ui";

type Picked = Decision["picks"][number];
type Attempt = {
  persona: Person; step: number; word: string; answer: string; clue: string; guess: string;
  cell: Cell; hit: boolean; blank: boolean;
};
type Omission = { cell: Cell; hit: boolean; count: number; rate: number; pick: Picked };
type Checkpoint = {
  position: number | null; date: string | null; state: Policy; pick: Picked;
  skipped: number; attempts: Attempt[]; omissions: Omission[];
};
export type Feedback = {
  date: string; round: number; trial: number; position: number; sample_digest: string;
  layout_count: number; combination_count: number;
  boards: Decision["boards"]; checkpoints: Checkpoint[];
};

function rate(point: Checkpoint, cell: Cell) {
  const [hits, misses] = point.state.counts[cell];
  return hits / (hits + misses);
}
function equivalent(a: Attempt, o: Omission) {
  return a.cell === o.cell && a.hit === o.hit;
}

function HitRates({ points, at, seek, selected, omitted }: {
  points: Checkpoint[]; at: number; seek: (k: number) => void; selected?: Cell; omitted?: Omission;
}) {
  const last = points.length - 1;
  const x = (i: number) => 200 * i / last;
  const y = (value: number) => 32 - 30 * value;
  return <section className="feedback-rates" aria-label="Hit rates by checkpoint">
    <div className="feedback-rate feedback-slider">
      <h3>Earlier updates</h3>
      <div>
        <Slider label="Feedback checkpoint" min={0} max={last} value={at} onChange={seek}
          valueText={at ? `After round ${at} of ${last}` : "Starting rates, before any feedback"} />
        <div className="feedback-ticks">{points.map((point, k) => <button key={k} type="button"
          aria-pressed={at === k} onClick={() => seek(k)} style={{ left: pct(k / last, 3) }}
          aria-label={k ? `After round ${k}, ${when(point.date!)}` : "Start with no feedback"}>{k || "Start"}</button>)}</div>
      </div>
      <strong>{at} of {last}</strong>
    </div>
    {CELLS.map(cell => {
      const history = points.map(point => rate(point, cell));
      const without = omitted?.cell === cell;
      const current = without ? omitted.rate : history[at];
      const line = history.map((v, i) => `${x(i)},${y(v)}`);
      return <div key={cell} className={"feedback-rate" + (selected === cell ? " selected" : "")}>
        <span>{CELL[cell]}</span>
        <svg viewBox="0 0 200 34" preserveAspectRatio="none" role="img"
          aria-label={CELL[cell] + " from start, " + history.map(value => pct(value, 2)).join(", ")}>
          <path d="M0 17H200" className="midline" />
          <path d={`M${x(at)} 0V34`} className="checkpoint-mark" />
          <polyline points={line.join(" ")} className="rest" />
          <polyline points={line.slice(0, at + 1).join(" ")} className="included" />
          {history.map((value, i) => <circle key={i} cx={x(i)} cy={y(value)} r={i === at ? 4.3 : 2.9}
            className={i <= at ? "included" : "rest"}><title>{i ? "Round " + i : "Start"} · {pct(value, 2)}</title></circle>)}
          {without && <rect x={x(at) - 4.5} y={y(current) - 4.5} width="9" height="9" rx="2" className="omitted-point" />}
        </svg>
        <b>{pct(current, 1)}</b>
      </div>;
    })}
    <div className="between quiet"><span>Hit rates · 0–100%</span>
      <span>{omitted ? "One outcome omitted" : at ? "Through round " + at : "Starting rates"}</span></div>
  </section>;
}

const steps = Array.from({ length: 8 }, (_, i) => i + 1);
const verdict = (turn: Attempt) => turn.hit ? "Hit" : turn.blank ? "Blank" : "Miss";

function Attempts({ point, active, select }: {
  point: Checkpoint; active: Attempt; select: (turn: Attempt) => void;
}) {
  const rows = PEOPLE.map(who => point.attempts.filter(a => a.persona === who).sort((a, b) => a.step - b.step));
  function move(e: KeyboardEvent<HTMLButtonElement>, reader: number, step: number) {
    const row = Math.min(rows.length - 1, Math.max(0, reader + (e.key === "ArrowDown" ? 1 : e.key === "ArrowUp" ? -1 : 0)));
    const next = { ArrowRight: step + 1, ArrowLeft: step - 1, ArrowDown: step,
      ArrowUp: step, Home: 1, End: rows[row].length }[e.key];
    if (next === undefined) return;
    e.preventDefault();
    const turn = rows[row][Math.max(0, Math.min(rows[row].length, next) - 1)];
    if (turn === active) return;
    select(turn);
    e.currentTarget.closest(".feedback-matrix")
      ?.querySelector<HTMLButtonElement>(`[data-move="${row}-${turn.step}"]`)?.focus();
  }
  return <div className="feedback-matrix" role="group" aria-label="Recorded attempts by reader">
    <span className="sr-only">Use the arrow keys to select a reader and attempt.</span>
    <div className="feedback-steps" aria-hidden="true"><span>Step</span>{steps.map(i => <span key={i}>{i}</span>)}</div>
    {PEOPLE.map((who, row) => <div className="feedback-steps" key={who}>
      <span><ReaderIcon who={who} />{PERSON[who].label}</span>
      {steps.map(i => {
        const turn = rows[row][i - 1];
        if (!turn) return <span className="skipped" key={i} title="Skipped after stopping">
          <Minus /><span className="sr-only">{PERSON[who].name} · Step {i} · Skipped</span>
        </span>;
        const label = `${PERSON[who].name} · Step ${i} · ${verdict(turn)} · ${turn.answer}`;
        return <button key={i} type="button" data-move={row + "-" + i} aria-label={label} title={label}
          className={verdict(turn).toLowerCase()} aria-pressed={active === turn} tabIndex={active === turn ? 0 : -1}
          onClick={() => { if (turn !== active) select(turn); }} onKeyDown={e => move(e, row, i)}>
          {turn.hit ? <Check /> : turn.blank ? <Circle /> : <X />}
        </button>;
      })}
    </div>)}
    <div className="feedback-key">
      <span><Check />Hit</span><span><X />Miss</span><span><Circle />Blank</span><span><Minus />Skipped</span>
    </div>
  </div>;
}

function AttemptDetail({ turn, position, point, omission, removed, toggle }: {
  turn: Attempt; position: number; point: Checkpoint; omission: Omission;
  removed: boolean; toggle: () => void;
}) {
  const { mark } = useApp();
  const result = turn.hit ? "hit" : "miss";
  const outcomes = omission.count + " " + result + (omission.count === 1 ? "" : turn.hit ? "s" : "es");
  const changed = omission.pick.id !== point.pick.id;
  const replay = href("replay", { run: mark.run, position }) + "/" + turn.persona + "/" + turn.step;
  return <section className="feedback-attempt" aria-label="Selected attempt">
    <div aria-live="polite" aria-atomic>
      <div className="between"><h3><ReaderIcon who={turn.persona} />{PERSON[turn.persona].name}</h3>
        <span className="quiet">{longId(turn.word)} · Step {turn.step}</span></div>
      <p>{turn.clue}</p>
      <div className="feedback-answer">
        <span>Guess <b>{turn.blank ? "Blank" : turn.guess}</b></span>
        <span>Answer <b>{turn.answer}</b></span>
        <strong className={turn.hit ? "right" : "wrong"}>{turn.hit ? "Hit" : "Miss"}</strong>
      </div>
      <div className="feedback-impact">
        <div className="between"><b>{CELL[turn.cell]}</b>
          <span>{pct(rate(point, turn.cell), 2)} <ArrowRight /><strong>{pct(omission.rate, 2)}</strong></span></div>
        <small>{removed ? <>
          {omission.count === 1 ? `Omitted the only ${result}.` : `Omitted one of ${outcomes}.`} {changed ? "The puzzle changed." : "The puzzle stayed the same."}
        </> : <>{outcomes} in this group. {changed ? "Removing one changes the puzzle." : "Removing one keeps the same puzzle."}</>}</small>
      </div>
    </div>
    <div className="between">
      <button type="button" className={removed ? "secondary" : "primary"} onClick={toggle}>
        {removed ? <><RotateCcw />Restore {result}</> : <>Omit this {result}</>}
      </button>
      <a className="text-action" href={replay}>Replay attempt <ArrowUpRight /></a>
    </div>
  </section>;
}

function FeedbackBody({ data, trace, url }: { data: Feedback; trace: Replay; url: string }) {
  const { run } = useApp();
  const { checkpoints: points, boards } = data;
  const last = points.length - 1;
  const [at, setCheckpoint] = useState(last);
  const [round, setRound] = useState(last);
  const [turn, setTurn] = useState<Attempt | undefined>(points[last].attempts[0]);
  const [removed, omit] = useState(false);
  const point = points[at];
  const earlier = points[round];
  const omission = turn && point.omissions.find(o => equivalent(turn, o));
  const omitted = removed ? omission : undefined;
  const pick = omitted?.pick ?? point.pick;
  const saved = pick.id === trace.choice.id;
  const control = pick.id === trace.control?.choice.id;
  const scores = saved ? trace.metrics.solved : control ? trace.control?.metrics.solved : undefined;
  const name = saved && control ? "Shared puzzle" : saved ? "Learning puzzle" : control ? "Control puzzle" : "Alternative puzzle";
  const board = boards[pick.id];
  const baseline = omitted ? point.pick : points[0].pick;
  const { prior, affected, diff } = compareChoice(board, boards[baseline.id]);
  const same = pick.id === baseline.id;
  const changed = point.omissions.filter(o => o.pick.id !== point.pick.id);
  const example = omitted ? changed.indexOf(omitted) : -1;
  const sensitive = changed.reduce((sum, o) => sum + o.count, 0);
  const total = point.omissions.reduce((sum, o) => sum + o.count, 0);
  function select(k: number, attempt = points[k].attempts[0]) {
    setRound(k); setTurn(attempt); omit(false);
  }
  function seek(k: number) { setCheckpoint(k); select(k); }
  function showChange() {
    // Show one actual attempt for each distinct group and outcome that changes the pick.
    if (changed.length === 1 && example === 0) { omit(false); return; }
    const next = changed[(example + 1) % changed.length];
    for (let k = 1; k <= at; k++) {
      const attempt = points[k].attempts.find(a => equivalent(a, next));
      if (attempt) { select(k, attempt); omit(true); return; }
    }
  }
  return <>
    <div className="between feedback-head">
      <h3>{run?.kind === "suite" && `Trial ${n(data.trial)} · `}Round {data.round} · {when(data.date)}</h3>
      <a className="text-action" href={url + ".json"} download><Download />Feedback JSON</a>
    </div>
    <p className="feedback-intro">Move through earlier updates. The creator picks from the same {n(data.layout_count)} {data.layout_count === 1 ? "layout" : "layouts"} for {when(data.date, "tiny")}.</p>
    <div className="feedback-pair">
      <HitRates points={points} at={at} seek={seek} selected={turn?.cell} omitted={omitted} />
      <ChoicePreview chosen={pick} board={board} affected={affected} name={name} scores={scores}>
        {same ? <Check /> : <Split />}
        <span>{omitted ? (same ? "Omission leaves the choice unchanged." : "Omission changes the choice. " + diff + ".") :
          (same ? "Same choice as the control." : diff + " vs control.")} {!scores && "No saved scores."}</span>
      </ChoicePreview>
    </div>
    {turn && omission && earlier.position && earlier.date ? <>
      <div className="feedback-pair feedback-record">
        <section aria-label="Earlier rounds">
          <div className="between">
            <h3>Recorded attempts</h3>
            <div className="feedback-rounds">Round
              <div className="segment" role="group" aria-label="Attempt round">
                {points.slice(1, at + 1).map((p, i) => <button key={i} type="button" aria-pressed={round === i + 1}
                  aria-label={`Round ${i+1}, ${when(p.date!)}`} onClick={() => select(i + 1)}>{i + 1}</button>)}
              </div>
            </div>
          </div>
          <div className="quiet">{when(earlier.date)} · {earlier.attempts.length} tried · {earlier.skipped} skipped</div>
          <Attempts point={earlier} active={turn} select={attempt => select(round, attempt)} />
        </section>
        <AttemptDetail turn={turn} position={earlier.position} point={point} omission={omission} removed={removed}
          toggle={() => omit(!removed)} />
      </div>
      <div className="between feedback-summary">
        <div><b>Removing one outcome changes the puzzle in {sensitive} of {total} cases.</b>
          <p>All other attempts stay fixed. This check runs no new plays and never edits the saved run.</p></div>
        {sensitive > 0 && <button type="button" className="text-action" onClick={showChange}>
          {example < 0 ? <>Try an example <ArrowRight /></> : changed.length > 1 ?
            <>Next example <ArrowRight /></> : <>Restore outcome <RotateCcw /></>}
        </button>}
      </div>
    </> : <p className="feedback-summary">The starting rates contain no reader feedback. Move to round 1 to inspect individual attempts.</p>}
    <Disclosure title="See all eight clues">
      <ChoiceClues board={board} prior={prior} affected={affected} reference={omitted ? "Before omission" : "Control"} />
    </Disclosure>
    <Disclosure title="How feedback shapes the choice">
      <p>Each rate is hits divided by attempts, including the starting counts. A wrong guess or blank adds a miss. Skipped clues add nothing. Outcomes in the same group with the same result have identical effects.</p>
      <table>
        <thead><tr><th>Including prior</th><th>Hits</th><th>Misses</th><th>Start</th><th>Checkpoint</th></tr></thead>
        <tbody>{CELLS.map(cell => {
          const [hits, misses] = point.state.counts[cell];
          const exclude = omitted?.cell === cell ? omitted : undefined;
          return <tr key={cell}><th>{CELL[cell]}</th><td>{hits - Number(!!exclude?.hit)}</td>
            <td>{misses - Number(exclude?.hit === false)}</td><td>{pct(rate(points[0], cell), 2)}</td>
            <td>{pct(exclude?.rate ?? rate(point, cell), 2)}</td></tr>;
        })}</tbody>
      </table>
      <p>The creator compares {n(data.combination_count)} clue combinations for this date. Lower forecast loss is better. Green letters mark new answers or revised clues compared with {omitted ? "the unaltered checkpoint" : "the control"}.</p>
      <p>Forecasts are expected solves out of eight. Scores appear only for exact matches to a saved learning or control puzzle. Removing an outcome never changes the run or any later feedback.</p>
      <Fingerprint label="Layout sample" text={data.sample_digest} />
      <Fingerprint label="Chosen puzzle" text={pick.id} />
    </Disclosure>
  </>;
}

function FeedbackRequest({ trace }: { trace: Replay }) {
  const { mark } = useApp();
  const url = pathFor(mark) + "/feedback";
  const data = useData<Feedback>(url);
  return <div className="feedback">
    <Remote value={data} pending="Tracing the earlier attempts and puzzle choices…">
      {result => <FeedbackBody data={result} trace={trace} url={url} />}
    </Remote>
  </div>;
}

export function TraceFeedback({ trace }: { trace: Replay }) {
  const { run } = useApp();
  const [open, toggle] = useState(false);
  if (run?.status !== "completed" || !["training", "suite"].includes(run.kind) ||
      trace.round < 2 || trace.round > 5 || !trace.update || !trace.control) return null;
  return <>
    <button type="button" className="text-action trace-feedback" aria-haspopup="dialog" onClick={() => toggle(true)}>
      <GitBranch />Trace feedback
    </button>
    {open && createPortal(<Drawer title="Trace feedback" wide close={() => toggle(false)}>
      <FeedbackRequest trace={trace} />
    </Drawer>, document.body)}
  </>;
}
