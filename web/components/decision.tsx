import { ArrowRight, Check, SlidersHorizontal, Split } from "lucide-react";
import { useState, type ReactNode } from "react";
import { createPortal } from "react-dom";
import { CELL, n, pathFor, pct, PERSON, target, useApp, useData, when } from "@/lib/local";
import { PEOPLE, type Cell, type Replay, type Scores, type Word } from "@/lib/model";
import { cells } from "./board";
import { Disclosure, Drawer, Fingerprint, ReaderIcon, Remote } from "./ui";

export type Decision = {
  date: string; round: number; layout_count: number; combination_count: number; sample_digest: string;
  groups: { key: Cell; initial: number; used: number; hits: number; misses: number }[];
  enabled: number; smallest: number[];
  boards: Record<string, { grid: string[]; layout_id: string; words: Word[]; crossings: number }>;
  picks: { id: string; loss: number; expected: Scores }[];
  measured?: { scores: Scores[]; boards: number; attempts: number; digest: string };
};

type Picked = Decision["picks"][number];
type BoardChoice = Decision["boards"][string];

export function compareChoice(board: BoardChoice, base: BoardChoice) {
  const prior = new Map(base.words.map(w => [w.answer, w.clue]));
  const changed = board.words.filter(w => w.clue !== prior.get(w.answer));
  const added = changed.filter(w => !prior.has(w.answer)).length;
  const affected = new Set(changed.map(w => w.id));
  const diff = changed.length === 0 ? "Different layout" : [
    added > 0 && `${added} new answer${added !== 1 ? "s" : ""}`,
    changed.length > added && `${changed.length - added} revised clue${changed.length - added !== 1 ? "s" : ""}`,
  ].filter(Boolean).join(" and ");
  return { prior, affected, diff };
}

export function ChoicePreview({ chosen, board, affected, name, scores, children }: {
  chosen: Picked; board: BoardChoice; affected: Set<string>; name: string; scores?: Scores; children: ReactNode;
}) {
  return <div className="decision-result" aria-live="polite" aria-atomic>
    <div className="mini-grid" key={chosen.id} aria-hidden="true">
      {cells(board.words).map(cell => {
        const letter = board.grid[cell.r][cell.c];
        const highlight = cell.slots.some(key => affected.has(key));
        return <span key={cell.index} className={letter === "#" ? "blocked" : highlight ? "new" : ""}>
          {letter === "#" ? "" : letter}
        </span>;
      })}
    </div>
    <div className="prediction-list">
      <b>{name}</b>
      <div className="decision-header"><span>Reader</span><span>Forecast</span><span>Score</span></div>
      {PEOPLE.map(who => <div key={who} className="decision-reader">
        <span><ReaderIcon who={who} />{PERSON[who].label}</span>
        <b>{chosen.expected[who].toFixed(2)}</b>
        <span className={scores && target(scores[who]) ? "score-hit" : undefined}>
          {scores?.[who] ?? <span aria-label="No saved score">—</span>}
        </span>
      </div>)}
      <div className="between"><span>Forecast loss</span><b>{chosen.loss.toFixed(4)}</b></div>
    </div>
    <div className="decision-diff">{children}</div>
  </div>;
}

export function ChoiceClues({ board, prior, affected, reference = "Control" }: {
  board: BoardChoice; prior: Map<string, string>; affected: Set<string>; reference?: string;
}) {
  return <ol className="decision-words">{board.words.map(w => <li key={w.id}>
    <span>{w.id}</span>
    <div><b className={affected.has(w.id) ? "added" : ""}>{w.answer}</b> {w.clue}
      {affected.has(w.id) && <small>{prior.has(w.answer) ? `${reference} · ${prior.get(w.answer)}` : "New answer"}</small>}
    </div>
  </li>)}</ol>;
}

function DecisionBody({ data, trace }: { data: Decision; trace: Replay }) {
  const { groups, boards, picks, enabled, smallest } = data;
  const { mark } = useApp();
  const [mask, setMask] = useState(mark.control ? 0 : enabled);
  const chosen = picks[mask];
  const board = boards[chosen.id];
  const base = boards[picks[0].id];
  const matchesInitial = chosen.id === picks[0].id;
  const matchesSaved = chosen.id === picks[enabled].id;
  const name = matchesInitial && matchesSaved ? "Shared puzzle" : matchesSaved
    ? "Learning puzzle" : matchesInitial ? "Control puzzle" : "Alternative puzzle";
  const { prior, affected, diff } = compareChoice(board, base);
  const least = groups.filter((_, i) => !!(smallest[0] & 1 << i)).length;
  const counts = Object.keys(boards).length;
  const original = matchesSaved ? trace : matchesInitial ? trace.control : undefined;
  const scores = data.measured?.scores[mask] ?? original?.metrics.solved;
  const active = groups.filter((_, i) => !!(mask & 1 << i)).length;
  return <section className="decision">
    <div className="between">
      <h3>Round {data.round} · {when(data.date)}</h3>
      <span className="quiet">{n(data.layout_count)} layouts</span>
    </div>
    <p>Switch earlier learning on or off for each clue group. The creator picks again from the same options.</p>
    <ChoicePreview chosen={chosen} board={board} affected={affected} name={name} scores={scores}>
      {matchesInitial ? <Check /> : <Split />}
      <span>{matchesInitial ? "Same choice as the control." : diff + " vs control."} {!scores && "No plays recorded here."}
        {data.measured && " All 32 settings have recorded scores."}</span>
    </ChoicePreview>
    <div className="between rate-head">
      <h3>Rates in use</h3>
      {enabled ? <div className="segment" role="group" aria-label="Rate preset">
        <button aria-pressed={mask === 0} onClick={() => setMask(0)}>Initial</button>
        <button aria-pressed={mask === enabled} onClick={() => setMask(enabled)}>Learned</button>
      </div> : <span className="quiet">No rates changed</span>}
    </div>
    <div className="decision-options">
      {groups.map((g, i) => {
        const flag = 1 << i;
        const on = !!(mask & flag);
        const same = !(enabled & flag);
        return <button key={g.key} role="switch" aria-checked={on} disabled={same}
          aria-label={`${CELL[g.key]} · use ${pct(g.used, 1)} instead of ${pct(g.initial, 1)}`}
          onClick={() => setMask(mask ^ flag)}>
          <span><strong>{CELL[g.key]}</strong>
            <small>{g.hits} hits · {g.misses} misses{same && " · unchanged"}</small>
          </span>
          <span className="toggle-values"><span className={on ? "" : "current"}>{pct(g.initial, 1)}</span>
            <ArrowRight /><span className={on ? "current" : ""}>{pct(g.used, 1)}</span>
          </span>
          <span aria-hidden="true" className="toggle-lamp">{on && <Check />}</span>
        </button>;
      })}
    </div>
    <div className="sufficient">
      <b>{least === 0 ? "Both policies made the same choice." :
        least === 1 ? "One rate can reproduce the learning puzzle." :
        `The learning puzzle needs at least ${least} rate changes.`}</b>
      <p>{n(picks.length)} combinations produced {counts} distinct {counts === 1 ? "puzzle" : "puzzles"}.</p>
      {least > 0 && smallest[0] !== enabled && <button className="text-action" onClick={() => setMask(smallest[0])}>
        <SlidersHorizontal />Try {smallest.length === 1 ? "the" : "a"} smallest set
      </button>}
    </div>
    <Disclosure title="See all eight clues">
      <ChoiceClues board={board} prior={prior} affected={affected} />
    </Disclosure>
    <Disclosure title="How the comparison works">
      <p>{active} of {groups.length} groups use the rates from before this round. The rest use their starting rates. The counts above exclude the starting values and this round’s own guesses.</p>
      <p>The engine compared {n(data.combination_count)} clue combinations under every rate setting. Lower forecast loss is better. The highlighted letters belong to new or reworded answers.</p>
      <p>Scores only appear when a puzzle matches a saved play. These switches never change your history, run new players or affect later rounds.</p>
      {data.measured && <>
        <p>The readers played {n(data.measured.boards)} distinct puzzles here and made {n(data.measured.attempts)} attempts.
          Settings that chose the same puzzle share its scores.</p>
        <Fingerprint label="Measured choices" text={data.measured.digest} />
      </>}
      <Fingerprint label="Layout sample" text={data.sample_digest} />
    </Disclosure>
  </section>;
}

function DecisionRequest({ trace }: { trace: Replay }) {
  const { mark } = useApp();
  const result = useData<Decision>(pathFor(mark) + "/rates");
  return <Remote value={result} pending="Checking the choices against both saved puzzles…">
    {data => <DecisionBody trace={trace} data={data} />}
  </Remote>;
}

export function ExploreRates({ trace, onOpen }: { trace: Replay; onOpen?: () => void }) {
  const { run } = useApp();
  const [open, toggle] = useState(false);
  if (run?.status !== "completed" || !["training", "suite"].includes(run.kind) ||
      trace.round < 2 || !trace.update || !trace.control) return null;
  return <>
    <button type="button" className="text-action explore-rates"
      onClick={() => { onOpen?.(); toggle(true); }}>
      <SlidersHorizontal />Try the rates
    </button>
    {open && createPortal(<Drawer title="What shaped this puzzle?" close={() => toggle(false)} wide>
      <DecisionRequest trace={trace} />
    </Drawer>, document.body)}
  </>;
}
