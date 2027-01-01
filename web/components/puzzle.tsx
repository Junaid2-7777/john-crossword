import { CalendarDays, ChevronDown, ChevronLeft, ChevronRight } from "lucide-react";
import type { ReactNode } from "react";
import { go, hasControl, href, KIND, n, useApp, when } from "@/lib/local";
import { IconButton } from "./ui";

function CreatorVersion() {
  const { mark, reader, step, view } = useApp();
  function choose(control: boolean) {
    if (control === !!mark.control) return;
    window.location.hash = href(view, { ...mark, control }) + (reader ? "/" + reader : "") + (step ? "/" + step : "");
  }
  return <div className={view === "replay" ? "segment policy-switch" : "segment"} role="group" aria-label="Creator version">
    <button type="button" aria-pressed={!mark.control} onClick={() => choose(false)}>Learning</button>
    <button type="button" aria-pressed={!!mark.control} onClick={() => choose(true)}>Control</button>
  </div>;
}

export function PuzzleTitle({ title, date, children }: { title: string; date: string; children?: ReactNode }) {
  const { mark, run, view, show } = useApp();
  const count = run?.done || 1;
  const at = mark.position;
  const change = (delta: number) => go(view, { ...mark, position: at + delta });
  const part = run?.kind === "suite"
    ? `Trial ${n(Math.ceil(at / 5))} · Round ${(at - 1) % 5 + 1}`
    : run && run.kind !== "practice" ? `${KIND[run.kind]} · ${run.kind === "training" ? "Round" : "Puzzle"} ${at}/${run.total}` : "Practice";
  return <div className="section-head puzzle-head">
    <h1>{title}</h1>
    <div className="puzzle-controls">
      {children}
      {(view === "play" || view === "replay") && hasControl(run) && <CreatorVersion />}
      <div className="puzzle-switch">
        {count > 1 && <IconButton icon={ChevronLeft} label="Previous puzzle" disabled={at <= 1} onClick={() => change(-1)} />}
        <button type="button" className="choose" aria-haspopup="dialog" onClick={() => show("pick")}>
          <CalendarDays /><span>{when(date)}</span><span className="switch-round">{part}</span><ChevronDown />
        </button>
        {count > 1 && <IconButton icon={ChevronRight} label="Next puzzle" disabled={at >= count} onClick={() => change(1)} />}
      </div>
    </div>
  </div>;
}
