import { ArrowDown, ArrowRight, BookOpen, Check, Pause, Play, RotateCcw, SkipBack, SkipForward } from "lucide-react";
import { useEffect, useState, type CSSProperties } from "react";
import { createPortal } from "react-dom";
import { human, n, pathFor, useApp, useData, usePageVisible, when } from "@/lib/local";
import type { Result } from "@/lib/model";
import { cells, longId, path } from "./board";
import { PlaybackSpeed, Slider } from "./range";
import { Disclosure, Drawer, Fingerprint, IconButton, Problem, Remote, TopicName } from "./ui";

export type Placement = {
  layout_id: string; manifest_digest: string; nodes: number; first_solution: number | null;
  layouts: number; selected_at: number; method: "growth" | "starter" | "chain";
  second_pass: boolean; reused: boolean; seed: number; steps: { word: string; node: number }[];
};

export function Construction({ result, close }: { result: Result; close: () => void }) {
  const { mark } = useApp();
  const loaded = useData<Placement>(pathFor(mark) + (mark.control ? "/control" : "") + "/placements");
  const { choice } = result;
  return createPortal(<Drawer wide title="How the grid was built" close={close}>
    <Remote value={loaded} pending="Retracing this grid’s search…">
      {trace => trace.layout_id === choice.layout_id && trace.manifest_digest === choice.manifest_digest &&
        trace.steps.length === 8 && new Set(trace.steps.map(s => s.word)).size === 8 &&
        trace.steps.every(s => choice.words.some(w => w.id === s.word)) ?
        <PlacementPlayer trace={trace} result={result} close={close} /> :
        <Problem>The reconstructed search differs from this puzzle.</Problem>}
    </Remote>
  </Drawer>, document.body);
}

function PlacementPlayer({ trace, result, close }: { trace: Placement; result: Result; close: () => void }) {
  const { open, mark } = useApp();
  const visible = usePageVisible();
  const { choice, puzzle } = result;
  const { steps } = trace;
  const [animate, play] = useState(() => !window.matchMedia("(prefers-reduced-motion: reduce)").matches);
  const [at, step] = useState(animate ? 0 : 3);
  const [speed, setSpeed] = useState(1);
  const last = at === steps.length - 1;
  const order = steps.map(item => choice.words.find(w => w.id === item.word)!);
  const word = order[at];
  const prior = new Set(order.slice(0, at).map(w => w.id));
  const active = path(word);
  const grid = cells(choice.words);
  const joins = active.flatMap(pos => {
    const id = grid[pos].slots.find(k => prior.has(k));
    return id ? [{ id, letter: choice.grid[grid[pos].r][grid[pos].c] }] : [];
  });
  const seen = grid.filter(c => c.slots.some(id => prior.has(id) || id === word.id));
  const links = seen.filter(c => c.slots.filter(id => prior.has(id) || id === word.id).length > 1).length;
  const between = steps[at].node - (at ? steps[at - 1].node : 0) - 1;
  const alternate = choice.selection.runner_up;
  useEffect(() => {
    if (!animate || !visible) return;
    const timer = setTimeout(() => {
      if (last) play(false);
      else step(i => i + 1);
    }, (last ? 450 : 1850) / speed);
    return () => clearTimeout(timer);
  }, [animate, at, last, speed, visible]);

  function jump(next: number) {
    play(false); step(Math.max(0, Math.min(steps.length - 1, next)));
  }
  function read() {
    const detail = result.evidence[word.id];
    close();
    open({ day: puzzle.news_date, id: word.article_id, span: detail.variants[word.variant_index].evidence,
      answer: word.answer });
  }
  return <div className="construction">
    <div className="between">
      <b>{when(puzzle.news_date, "long")}{mark.control && " · Control"}</b>
      <span className="quiet">{links} {links === 1 ? "crossing" : "crossings"} · {seen.length} squares</span>
    </div>
    <div className="placement-stage">
      <div className="board" role="img" aria-label={`Grid after ${at + 1} placements. ${links} crossings.${last ? " All eight entries connected." : ""}`}>
        {grid.map(({ index, slots, r, c, number }) => {
          const placed = slots.some(id => prior.has(id));
          const position = active.indexOf(index);
          if (!placed && position < 0)
            return <span key={index} aria-hidden className={slots.length ? "waiting-cell" : "block"} />;
          return <span key={index} aria-hidden className={position < 0 ? "tile" : placed ? "tile cursor" : "tile selected"}>
            {number && <span className="number">{number}</span>}
            <span className={placed ? "letter" : "letter ink-in"} style={{ "--at": position } as CSSProperties}>{choice.grid[r][c]}</span>
          </span>;
        })}
      </div>
      <div className="placement-list" role="group" aria-label="Placement order" onKeyDown={e => {
        const offset = { ArrowUp: -1, ArrowLeft: -1, ArrowRight: 1, ArrowDown: 1 }[e.key];
        if (!offset) return;
        const next = Math.max(0, Math.min(steps.length - 1, at + offset));
        e.preventDefault();
        jump(next);
        e.currentTarget.querySelectorAll("button")[next]?.focus();
      }}>
        {order.map((w, i) => <button type="button" key={w.id} aria-current={at === i ? "step" : undefined}
          className={i <= at ? "placed" : ""} onClick={() => jump(i)}>
          <small>{i + 1}</small>
          <b>{w.answer}</b>
          <span>{w.id.slice(0, -1)}{w.direction === "down" ? <ArrowDown aria-label="Down" /> : <ArrowRight aria-label="Across" />}</span>
        </button>)}
      </div>
    </div>
    <div className="placement-transport">
      <Slider label="Placement step" min={1} max={steps.length} value={at + 1}
        valueText={`${at + 1} of ${steps.length} · ${word.answer}`} onChange={v => jump(v - 1)} />
      <div className="playback">
        <div>
          <IconButton label="First placement" icon={RotateCcw} onClick={() => jump(0)} />
          <span>{at + 1} / {steps.length}</span>
        </div>
        <div>
          <IconButton icon={SkipBack} disabled={at === 0} label="Previous placement" onClick={() => jump(at - 1)} />
          <IconButton icon={animate ? Pause : Play} className="play-button"
            label={animate ? "Pause construction" : last ? "Replay construction" : "Play construction"}
            onClick={() => { if (!animate && last) step(0); play(!animate); }} />
          <IconButton icon={SkipForward} disabled={last} label="Next placement" onClick={() => jump(at + 1)} />
        </div>
        <PlaybackSpeed speed={speed} setSpeed={setSpeed} construction />
      </div>
    </div>
    <div className="placement-detail" key={word.id} aria-live={animate ? "off" : "polite"}>
      <div className="between">
        <b>{longId(word.id)} · {word.answer}</b><TopicName topic={word.topic} />
      </div>
      <h3>{word.clue}</h3>
      <div className="crossing-list">
        {joins.length ? joins.map(({ id, letter }) => <button type="button" key={id}
          onClick={() => jump(order.findIndex(w => w.id === id))}>
          <b>{letter}</b> shared with {id}</button>) :
          <span className="quiet">{at ? "This entry connects later in the search." : "First word on the grid."}</span>}
      </div>
      <div className="between">
        <span>Search visit <b>{n(steps[at].node)}</b> of {n(trace.nodes)}</span>
        <button type="button" className="text-action" onClick={read}><BookOpen />Source article</button>
      </div>
      {between > 0 && <p className="quiet">The search visited {n(between)} other {between === 1 ? "placement" : "placements"} {at ? "between these steps" : "before this one"}.</p>}
      {last && <p className="connection-ok"><Check />All eight entries connected · {choice.crossings} crossings</p>}
    </div>
    <Disclosure title="How the search worked">
      <p>This replay follows the eight placements that led to the saved grid, in search order. The coordinates use the final centered board. Grey squares fill later. Blue marks a new crossing.</p>
      <p>{trace.method === "growth" ? "The constructor started with one horizontal word, then added intersecting answers." :
        `The constructor used a ${human(trace.method).toLowerCase()} frame. It filled the slot with the fewest options first.`} It checked space, shared letters and distinct news events.</p>
      <p>Grid seed {n(trace.seed)}. {trace.second_pass && "These placements came from a second pass with relaxed constraints. "}
        {trace.reused && "The new search had no usable pool, so this round reused the original day’s search. "}
        This pass found {n(trace.layouts)} distinct layouts. The selected grid appeared at visit {n(trace.selected_at)}.
        {trace.first_solution != null && ` The first legal grid appeared at visit ${n(trace.first_solution)}.`}</p>
      <p>After editorial checks and any sampling, the creator considered {n(choice.selection.layout_count)} layouts
        and {n(choice.selection.combination_count)} clue combinations. The chosen puzzle’s forecast loss was {choice.loss.toFixed(4)}.
        {alternate && ` The next difficulty profile scored ${alternate.loss.toFixed(4)}. Lower is better.`}</p>
      <Fingerprint label="Selected layout" text={trace.layout_id} />
      <Fingerprint label="Search manifest" text={trace.manifest_digest} />
    </Disclosure>
  </div>;
}
