import {
  ArrowDown, ArrowRight, ArrowUpRight, BookOpen, ChartNoAxesCombined, Check, ChevronRight,
  CircleCheck, CircleX, CornerDownRight, Download, Eye, EyeOff, FileDown, FileSearch,
  Grid2X2Plus, ListChecks, Pause, Play, RotateCcw, SkipBack, SkipForward, X,
} from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { CELL, href, n, pathFor, pct, PERSON, target, useApp, useData, usePageVisible } from "@/lib/local";
import { CELLS, PEOPLE, type Move, type Person, type Replay, type Result, type Word } from "@/lib/model";
import { Board, cells, directionFocus, longId, path, type BoardCell } from "./board";
import { ExploreRates } from "./decision";
import { Inspect } from "./inspect";
import { Construction } from "./placement";
import { PuzzleTitle } from "./puzzle";
import { IconButton, OpenLink, ReaderIcon, Remote, Select } from "./ui";

function Readers({ who, select, result }: { who: Person; select: (id: Person) => void; result: Result }) {
  return <div className="reader-tabs" role="group" aria-label="Choose a reader to replay">
    {PEOPLE.map(id => {
      const score = result.metrics.solved[id];
      return <button key={id} className={id} aria-pressed={who === id} type="button" onClick={() => select(id)}
        aria-label={`${PERSON[id].label} ${score} / 8${target(score) ? " In range" : ""}`}
        title={`${PERSON[id].name} solved ${score} of 8`}>
        <span className="reader-title"><ReaderIcon who={id} /><span>{PERSON[id].label}</span></span>{" "}
        <span className="reader-result"><strong>{score}<small> / 8</small></strong>{" "}
          {target(score) && <span className="in-range"><Check />In range</span>}
        </span>
        <span className="reader-meter" aria-hidden="true">{Array.from({ length: 8 }, (_, i) =>
          <i className={i < score ? "filled" : ""} key={i} />)}</span>
      </button>;
    })}
  </div>;
}

function Change({ trace, control, pause }: { trace: Replay; control: boolean; pause: () => void }) {
  const { mark, run } = useApp();
  const update = trace.update;
  const top = update && CELLS.filter(cell => update.delta[cell]).sort((a, b) =>
    Math.abs(update.rates_after[b] - update.rates_before[b]) -
    Math.abs(update.rates_after[a] - update.rates_before[a]))[0];
  const scores = (control ? trace.control! : trace).metrics;
  return <div className="change">
    <div className="between">
      <h2><ChartNoAxesCombined />{control ? "Fixed control" : update ? "Creator update" : run?.kind === "practice" ? "Prediction check" : "Frozen creator"}</h2>
      <div className="update-links">
        <ExploreRates trace={trace} onOpen={pause} />
        <OpenLink href={href("learning", mark)}>Learning</OpenLink>
      </div>
    </div>
    {update && top && !control
      ? <><div className="shift"><span>{CELL[top]}</span><strong>{pct(update.rates_before[top])}<ArrowRight />{pct(update.rates_after[top])}</strong></div>
        <p>{update.delta[top][0]} of {update.delta[top][0] + update.delta[top][1]} attempts in this group were correct. {trace.round === 5 ? "The creator froze its rates." : "This group changed most."}</p></>
      : <><div className="shift"><span>Readers in the 5–6 target</span><strong>{scores.in_band} of 3</strong></div>
        <p>{control ? "The control always chooses from the initial rates." : run?.kind === "practice"
          ? "One puzzle using initial rates. Run a five-round test to update them."
          : run?.kind === "audit" ? "Both follow-up puzzles use the rates learned after round five."
          : "All final puzzles use the rates learned after round five."}</p></>}
  </div>;
}

export function Verdict({ move }: { move?: Move }) {
  if (!move) return <span className="verdict skipped">Skipped</span>;
  return move.hit ? <span className="verdict right"><CircleCheck />Correct</span> :
    <span className="verdict wrong"><CircleX />{move.guess ? "Miss" : "Blank"}</span>;
}

function AttemptList({ ordered, moves, index, pick, inspect, who, control }: {
  ordered: Word[]; moves: Move[]; index: number; pick: (i: number) => void;
  inspect: (i: number) => void; who: Person; control: boolean;
}) {
  const { mark } = useApp();
  return <section className="attempts">
    <div className="between">
      <h2><ListChecks />{PERSON[who].label} attempts</h2>
      <div className="downloads">
        <a href={pathFor(mark) + (control ? "/control.json" : "/puzzle.json")} download><FileDown />Puzzle JSON</a>
        <a href={pathFor(mark) + "/trace.json"} download><Download />Full trace</a>
      </div>
    </div>
    <div className="move-list">
      <div className="move-head"><span>Step</span><span>Entry</span><span>Clue</span><span>Guess</span><span>Result</span></div>
      {ordered.map((word, i) => {
        const move = moves[i];
        return <div className={`move-row ${i === index ? "current" : ""}`} key={word.id}>
          <button type="button" onClick={() => pick(i)} aria-current={i === index ? "step" : undefined}>
            <span>{move ? i + 1 : "—"}</span>
            <strong>{word.id}</strong>
            <span className="move-clue">{word.clue} ({word.answer.length})</span>
            <span className="move-guess">{move?.guess || "—"}</span>
            <Verdict move={move} />
          </button>
          <IconButton label={`Inspect ${longId(word.id)}`} icon={ChevronRight} onClick={() => inspect(i)} />
        </div>;
      })}
    </div>
  </section>;
}

function Stage({ trace, control, who, setWho, blocked }: {
  trace: Replay; control: boolean; who: Person; setWho: (who: Person) => void;
  blocked: boolean;
}) {
  const { mark, boot, open } = useApp();
  const result = control && trace.control ? trace.control : trace;
  const { choice, audits, puzzle } = result;
  const moves = audits[who].attempts;
  const [index, setIndex] = useState(Math.min(4, moves.length - 1));
  const [running, run] = useState(false);
  const [speed, setSpeed] = useState(1);
  const [solution, reveal] = useState(false);
  const [inspecting, inspect] = useState(false);
  const root = useRef<HTMLDivElement>(null);
  const words = choice.words;
  const ordered = [
    ...moves.map(m => words.find(w => w.id === m.word)!),
    ...words.filter(w => !moves.some(m => m.word === w.id)),
  ];
  const word = ordered[Math.max(0, index)];
  const person = PERSON[who];
  const move = moves[index];
  const info = cells(words);
  const letters: Record<number, string> = {};
  const bad = new Set<number>();
  const shown = new Set<number>();
  const detail = result.evidence[word.id];
  const option = detail.variants[word.variant_index];
  const reading = audits[who].evidence_counts;
  const play = puzzle.plays.find(p => p.persona === who)!;
  const last = index >= moves.length - 1;
  const hitCount = moves.slice(0, index + 1).filter(m => m.hit).length;
  const atStart = index < 0;
  for (let k = 0; k <= index && k < moves.length; k++) {
    const attempt = moves[k];
    if (attempt.hit || (k === index && attempt.guess)) path(ordered[k]).forEach((at, i) => {
      if (!attempt.hit && !letters[at]) bad.add(at);
      letters[at] = attempt.guess[i];
    });
  }
  if (solution) {
    bad.clear();
    for (const w of words) path(w).forEach((at, i) => {
      if (letters[at] !== w.answer[i]) shown.add(at);
      letters[at] = w.answer[i];
    });
  }
  useEffect(() => {
    if (!running || blocked) return;
    const timer = setTimeout(() => {
      if (last) run(false);
      else setIndex(i => i + 1);
    }, (last ? 700 : 2050) / speed);
    return () => clearTimeout(timer);
  }, [running, last, index, speed, blocked]);
  function jump(i: number) {
    run(false); reveal(false); setIndex(Math.min(ordered.length - 1, Math.max(-1, i)));
  }
  function pickCell(cell: BoardCell) {
    const at = cell.slots.indexOf(word.id);
    const next = cell.slots[(at + 1) % cell.slots.length];
    jump(ordered.findIndex(w => w.id === next));
  }
  function toggle() {
    if (!running) {
      if (last || atStart) setIndex(0);
      reveal(false);
    }
    run(!running);
  }
  function select(next: Person) {
    const count = audits[next].attempts.length;
    setWho(next); jump(Math.min(count - 1, index));
  }
  function show(i: number, focus: boolean) {
    jump(i);
    if (focus) {
      root.current?.scrollIntoView({ block: "start", behavior: "instant" });
      root.current?.focus({ preventScroll: true });
    } else inspect(true);
  }
  function openSource() {
    run(false);
    open({ day: trace.date, id: word.article_id, span: option.evidence, answer: word.answer });
  }
  const description = atStart ? "Before the first attempt" : move ?
    `Attempt ${index + 1} of ${moves.length}` : "Skipped after stopping";
  const lettersKnown = move?.pattern.split("").filter(c => c !== ".").length || 0;
  return <>
    <div className="studio" ref={root} tabIndex={-1}>
      <div className="board-column">
        <Board info={info} word={word.id} letters={letters} bad={bad} revealed={shown}
          last={!solution && !atStart} description={`${person.name} · ${description}. Select a word to see its attempt.`}
          onPick={pickCell} onKey={e => directionFocus(e, info, pickCell)} />
        <div className="transport">
          <div className="chapters" role="group" aria-label="Jump to an entry">
            {ordered.map((entry, i) => <button type="button" key={entry.id}
              onClick={() => jump(i)}
              aria-current={i === index ? "step" : undefined} aria-label={`${moves[i] ? "Attempt " + (i + 1) : "Skipped"} · ${entry.id} (${longId(entry.id)})`}
              className={`chapter ${i <= index ? (moves[i]?.hit ? "hit" : moves[i] ? "miss" : "") : ""}`}
              title={`${longId(entry.id)} · ${entry.clue}`}>
              {entry.id}{i <= index && moves[i] && (moves[i].hit ? <Check /> : <X />)}
            </button>)}
          </div>
          <div className="playback">
            <div><IconButton icon={RotateCcw} label="Restart replay" onClick={() => jump(-1)} /></div>
            <div>
              <IconButton icon={SkipBack} label="Previous attempt" onClick={() => jump(index - 1)} disabled={atStart} />
              <IconButton className="play-button" icon={running ? Pause : Play}
                label={running ? "Pause replay" : last ? "Replay from start" : "Play replay"} onClick={toggle} />
              <IconButton icon={SkipForward} label="Next attempt" onClick={() => jump(index + 1)} disabled={last} />
            </div>
            <div>
              <Select className="speed" aria-label="Playback speed" value={speed} onChange={e => setSpeed(Number(e.target.value))}>
                {[0.5, 1, 1.5, 2, 3].map(v => <option value={v} key={v}>{v}×</option>)}
              </Select>
              <IconButton icon={solution ? EyeOff : Eye} label={solution ? "Hide solution" : "Show solution"}
                aria-pressed={solution} onClick={() => { run(false); reveal(!solution); }} />
            </div>
          </div>
        </div>
      </div>
      <div className="reader-column">
        <div>
          <div className="between reader-heading"><h2>Reader scores</h2><span>Target <b>5–6</b> of 8</span></div>
          <Readers result={result} who={who} select={select} />
          <div className="reader-facts"><span><BookOpen />{n(reading.headlines)} headlines · {n(reading.full_articles)} full articles</span>
            <span>{play.gave_up ? "Stopped at" : "Stops at"} {boot.rules.limits[who]} misses in a row</span></div>
        </div>
        <section className="attempt-focus" aria-label="Current attempt">
          <div key={who + index} className="move-in" aria-live={running ? "off" : "polite"} aria-atomic>
            <div className="between step-heading">
              <span className="entry-tag">{word.id.slice(0, -1)} {word.direction === "down" ? <ArrowDown /> : <ArrowRight />}{word.direction}</span>
              <span>{description}</span>
            </div>
            <h2 className="clue-title">{word.clue} <span>({word.answer.length})</span></h2>
            <div className="answer-line">
              {atStart ? <span className="quiet">No letters confirmed yet.</span> : <>
                <strong className={!move?.guess && !solution ? "muted-guess" : ""}>
                  {solution ? word.answer : move?.guess || (move ? "No guess" : "No attempt")}
                </strong>
                {solution ? <span className="verdict"><Eye />Solution</span> : <Verdict move={move} />}
                {!solution && <span className="hit-count">{hitCount} solved</span>}
              </>}
            </div>
          </div>
          <div className="move-reason">
            <CornerDownRight />
            <span>{solution ? `The creator estimated a ${pct(choice.forecast[who].word_probs[word.id])} chance of a hit.` :
              atStart ? "The reader will see the clues and a blank grid." :
              move?.reason || `The reader had already missed ${boot.rules.limits[who]} in a row.`}</span>
          </div>
          <div className="move-actions">
            <button className="text-action" disabled={atStart} onClick={() => { run(false); inspect(true); }}>
              <FileSearch />Inspect guess
            </button>
            <button className="text-action" onClick={openSource}><BookOpen />Source article<ArrowUpRight /></button>
          </div>
          <span className="sr-only">{lettersKnown} letters from previous hits</span>
        </section>
        <Change trace={trace} control={control} pause={() => run(false)} />
      </div>
    </div>
    <AttemptList ordered={ordered} moves={moves} index={index} who={who} control={control}
      pick={i => show(i, true)} inspect={i => show(i, false)} />
    {inspecting && <Inspect result={result} who={who} word={word} close={() => inspect(false)} />}
    <div className="below-links"><a href={href("play", mark)}>Play this puzzle <ArrowRight /></a></div>
  </>;
}

function Round({ trace }: { trace: Replay }) {
  const { mark, reader, covered } = useApp();
  const visible = usePageVisible();
  const [who, setWho] = useState<Person>(reader ?? "sports_fan");
  const [building, build] = useState(false);
  const control = !!mark.control;
  if (control && !trace.control) return <p>This puzzle has no control.{" "}
    <a href={href("replay", { ...mark, control: false })}>Open the saved puzzle</a></p>;
  return <>
    <PuzzleTitle title="Puzzle replay" date={trace.date}>
      <button className="secondary" type="button" aria-haspopup="dialog" onClick={() => build(true)}>
        <Grid2X2Plus />Grid search
      </button>
    </PuzzleTitle>
    <Stage key={control ? "control" : "adaptive"} trace={trace} control={control} who={who} setWho={setWho}
      blocked={building || covered || !visible} />
    {building && <Construction result={control ? trace.control! : trace} close={() => build(false)} />}
  </>;
}

export function ReplayView() {
  const { mark, reader } = useApp();
  const trace = useData<Replay>(pathFor(mark));
  return <Remote value={trace} pending="Reconstructing the puzzle and its three plays…">
    {data => <Round trace={data} key={mark.run + mark.position + (reader ?? "")} />}
  </Remote>;
}
