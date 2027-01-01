import { ChevronLeft, ChevronRight, History, SkipForward } from "lucide-react";
import { useEffect, useMemo, useState, type ReactNode } from "react";
import { human, n, useData } from "@/lib/local";
import { IconButton, Remote, Select } from "./ui";
import { Slider } from "./range";

type Sample = {
  sequence: number; event: string; status?: string; phase?: string; puzzle?: string;
  through?: number; plays?: number; attempts?: number;
};
type Timeline = { items: Sample[] };
type Metric = "through" | "plays" | "attempts" | "skipped";
type RenderEntry = (sequence: number) => ReactNode;

function steps(items: Sample[], field: Metric) {
  let max = 0;
  let count = 0;
  let current: number | undefined;
  const values = items.map(point => {
    const value = field !== "skipped" ? point[field] :
      point.plays != null && point.attempts != null ? 8 * point.plays - point.attempts : undefined;
    if (value != null) {
      count++;
      current = value;
      max = Math.max(max, value);
    }
    return current;
  });
  if (count < 2 || max <= 0) return;
  // X is the local order of appends, independent of time or other jobs' writes.
  // The stair-step never interpolates measurements between recorded events.
  let path = "";
  let previous: number | undefined;
  values.forEach((value, i) => {
    if (value == null || value === previous) return;
    const x = (1000 * i / (items.length - 1)).toFixed(3);
    const y = (80 * (1 - value / max)).toFixed(3);
    path += path ? `H${x}V${y}` : `M${x},${y}`;
    previous = value;
  });
  return { max, values, path: path + "H1000" };
}

function DelayedEntry({ sequence, render }: { sequence: number; render: RenderEntry }) {
  // While scrubbing, update the local plot immediately. Only request the record
  // once the cursor settles, and never show the previous checkpoint's details.
  const [shown, setShown] = useState(sequence);
  useEffect(() => {
    if (sequence === shown) return;
    const timer = window.setTimeout(() => setShown(sequence), 95);
    return () => window.clearTimeout(timer);
  }, [sequence, shown]);
  return sequence === shown ? render(shown) : <div className="quiet" aria-busy="true">Entry #{n(sequence)}</div>;
}

function CheckpointPlot({ items, run, render }: { items: Sample[]; run: boolean; render: RenderEntry }) {
  const [selected, pick] = useState<number | null>(null);
  const [metric, setMetric] = useState<Metric>("through");
  const last = items.length - 1;
  const at = Math.min(selected ?? last, last);
  const point = items[at];
  const options = useMemo(() => {
    const labels = { through: run ? "Puzzles" : "Progress", plays: "Reader plays", attempts: "Attempts", skipped: "Untried clues" };
    return (Object.keys(labels) as Metric[]).flatMap(id => {
      if (id === "skipped" && !run) return [];
      const data = steps(items, id);
      return data ? [{ id, name: labels[id], ...data }] : [];
    });
  }, [items, run]);
  const graph = options.find(item => item.id === metric) ?? options[0];
  const value = graph?.values[at];
  const caption = [human((point.status || point.phase || point.event).replaceAll("-", " ")), point.puzzle].filter(Boolean).join(" · ");
  const choose = (i: number) => pick(i >= last ? null : Math.max(0, i));
  const position = `${n(at + 1)} of ${n(items.length)}`;
  return <>
    <div className="checkpoint-view">
      <div className="checkpoint-bar">
        <span>{caption} <small>#{n(point.sequence)}</small></span>
        {graph && <div>
          <strong>{value == null ? "No count yet" : n(value)}</strong>
          {options.length > 1 ? <Select aria-label="Checkpoint total" value={graph.id}
            onChange={event => setMetric(event.target.value as Metric)}>
            {options.map(option => <option key={option.id} value={option.id}>{option.name}</option>)}
          </Select> : <span>{graph.name}</span>}
        </div>}
      </div>
      {graph && <div className="checkpoint-chart">
        <div className="checkpoint-axis"><span>{n(graph.max)}</span><span>0</span></div>
        <div className="checkpoint-trace">
          <svg viewBox="0 0 1000 80" preserveAspectRatio="none" role="img"
            aria-label={`${graph.name}, cumulative by checkpoint up to ${n(graph.max)}`}>
            <path d={graph.path} vectorEffect="non-scaling-stroke" />
          </svg>
          <span style={{ left: 100 * at / last + "%" }}>
            {value != null && <i style={{ bottom: 100 * value / graph.max + "%" }} />}
          </span>
        </div>
      </div>}
      <div className="checkpoint-seek">
        <IconButton label="Previous checkpoint" icon={ChevronLeft} disabled={!at} onClick={() => choose(at - 1)} />
        <Slider label="Saved checkpoint" min={1} max={items.length} value={at + 1}
          onChange={v => choose(v - 1)} valueText={`${position}, ${caption}, entry ${n(point.sequence)}`} />
        <IconButton label="Next checkpoint" icon={ChevronRight} disabled={at === last} onClick={() => choose(at + 1)} />
        <IconButton label="Latest checkpoint" icon={SkipForward} disabled={at === last} onClick={() => choose(last)} />
      </div>
      <div className="checkpoint-notes">
        <span>Checkpoint {position}</span>
        {graph && <span>{graph.id === "skipped" ? "8 per play minus attempts" : "Cumulative counts in save order"}</span>}
      </div>
    </div>
    <DelayedEntry render={render} sequence={point.sequence} />
  </>;
}

export function Checkpoints({ first, latest, count, run, children }: {
  first: number; latest: number; count: number; run: boolean; children: RenderEntry;
}) {
  const [expanded, expand] = useState(false);
  const records = useData<Timeline>(expanded ? `/api/benchmarks/${first}/timeline` : null, latest);
  return <>
    <details className="checkpoint-panel" onToggle={event => expand(event.currentTarget.open)}>
      <summary><History />Saved checkpoints <span>{n(count)}</span><ChevronRight /></summary>
      {expanded && <Remote value={records}>{timeline =>
        <CheckpointPlot items={timeline.items} run={run} render={children} />
      }</Remote>}
    </details>
    {!run && !expanded && children(latest)}
  </>;
}
