import { createContext, useContext, useEffect, useState, useSyncExternalStore } from "react";
import type { Action, Boot, Cell, Kind, Live, Mark, Person, Run, RunSpec, SourceRef, Status, Topic, View } from "./model";
import { PEOPLE, VIEWS } from "./model";

export const PERSON: Record<Person, { name: string; label: string; topic: Topic; reads: string }> = {
  sports_fan: { name: "Sports fan", label: "Sports", topic: "sports", reads: "Sport, including cricket and football" },
  entertainment_fan: { name: "Entertainment fan", label: "Entertainment", topic: "entertainment", reads: "Film, music and celebrity news" },
  current_affairs_fan: { name: "Current affairs fan", label: "Current affairs", topic: "current_affairs", reads: "Politics, business and technology" },
};
export const TOPIC: Record<Topic, string> = {
  sports: "Sports", entertainment: "Entertainment", current_affairs: "Current affairs", other: "Other",
};
export const CELL: Record<Cell, string> = {
  full_direct: "Full article · direct", full_indirect: "Full article · indirect",
  headline_direct: "Headline · strong", headline_indirect: "Headline · low",
  headline_partial: "Headline · partial",
};
export const KIND: Record<Kind, string> = {
  training: "Training", suite: "Benchmark", practice: "Practice", finals: "Finals", audit: "Follow-up",
};
export const STATUS: Record<Status, string> = {
  preparing: "Preparing", running: "Running", pausing: "Pausing", paused: "Paused", stopping: "Stopping",
  cancelled: "Stopped", interrupted: "Interrupted", failed: "Failed", completed: "Complete",
};

export const n = (v: number) => v.toLocaleString("en-US");
export const pct = (v: number, digits = 0) => `${(v * 100).toFixed(digits)}%`;
export const signed = (v: number, digits = 2) => `${v > 0 ? "+" : ""}${v.toFixed(digits)}`;
export const human = (v: string) => v.replaceAll("_", " ").replace(/^./, c => c.toUpperCase());
export const target = (v: number) => v === 5 || v === 6;
export const when = (day: string, fmt: "short" | "long" | "date" | "tiny" = "date") =>
  new Intl.DateTimeFormat("en-GB", {
    timeZone: "UTC", day: "numeric", month: fmt === "long" ? "long" : "short",
    year: fmt === "date" || fmt === "long" ? "numeric" : undefined,
    weekday: fmt === "long" || fmt === "short" ? "short" : undefined,
  }).format(new Date(day + "T00:00:00Z"));
export const stamp = (iso: string, short = false) => new Intl.DateTimeFormat("en-GB", {
  timeZone: "Asia/Kolkata", month: short ? undefined : "short", day: short ? undefined : "numeric",
  hour: "2-digit", minute: "2-digit", hourCycle: "h23",
}).format(new Date(iso)) + " IST";
export function duration(sec: number) {
  if (sec < 60) return sec.toFixed(1) + " s";
  const h = Math.floor(sec / 3600);
  const m = Math.floor(sec % 3600 / 60);
  return (h ? h + "h " : "") + m + "m " + Math.floor(sec % 60) + "s";
}
export const active = (status?: Status) => !!status && ["preparing", "running", "pausing", "paused", "stopping"].includes(status);
export const canResume = (r: Run) => r.source === "local" && !r.unavailable && ["interrupted", "failed", "cancelled"].includes(r.status);
export function label(r: Run) {
  const prefix = KIND[r.kind];
  if (r.kind === "suite") return `${n(r.config.trials)} trials · ${r.config.budget === "full" ? "all news" : r.config.budget + " per topic"}`;
  if (r.kind === "practice") return `Practice · ${when(r.config.days[0], "tiny")}`;
  return `${prefix} · ${r.total} ${r.kind === "training" ? "rounds" : "puzzles"}`;
}
export function runTitle(r: Run) {
  return label(r) + (r.source === "reference" ? " · Included" : ` · ${stamp(r.created)} · ${r.id.slice(-4)}`);
}
export const pathFor = (m: Mark) => `/api/runs/${m.run}/rounds/${m.position}`;
// Suites alternate five-day blocks. Other runs store their dates in play order.
export function runDate(run: Run | undefined, position: number) {
  if (!run || run.unavailable) return;
  const { blocks, days } = run.config;
  const index = position - 1;
  if (run.kind === "suite" && blocks?.length) return blocks[Math.floor(index / 5) % blocks.length][index % 5];
  return days[index];
}
export const hasControl = (r?: Run) => r?.kind === "suite" || r?.kind === "training" || r?.kind === "audit";
export const href = (view: View, m: Mark, day?: string) =>
  `#${view}/${m.run}/${m.position}` +
  (m.control && (view === "replay" || view === "play") ? "/control" : "") +
  (day && view === "news" ? "/" + day : "") +
  (m.control && view === "news" ? "/control" : "");
export function go(view: View, m: Mark, day?: string) {
  window.location.hash = href(view, m, day);
}
function watchHash(fn: () => void) {
  window.addEventListener("hashchange", fn);
  return () => window.removeEventListener("hashchange", fn);
}
export function useLocation(boot: Boot) {
  const hash = useSyncExternalStore(watchHash, () => location.hash, () => "");
  const [v, r, p, d, extra, controlStep] = hash.slice(1).split("/");
  const view = VIEWS.find(x => x === v) || "replay";
  const run = /^[a-z0-9-]{1,64}$/.test(r || "") ? r : boot.default_run || "";
  const position = /^[1-9]\d{0,6}$/.test(p || "") ? Number(p) : boot.position || 1;
  const day = boot.library.editions.some(e => e.date === d) ? d : undefined;
  const control = view === "news" ? (day ? extra : d) === "control" :
    (view === "replay" || view === "play") && d === "control";
  const reader = view === "replay" ? PEOPLE.find(who => who === (control ? extra : d)) : undefined;
  const attempt = control ? controlStep : extra;
  const step = reader && /^[1-8]$/.test(attempt || "") ? Number(attempt) : undefined;
  const mark: Mark = { run, position, control };
  return { view, mark, day, reader, step };
}

export async function request<T>(url: string, options?: RequestInit): Promise<T> {
  const response = await fetch(url, { cache: "no-store", ...options });
  const payload = await response.json();
  if (!response.ok) throw new Error(payload.error || `Request failed (${response.status})`);
  return payload as T;
}
export function post<T>(boot: Boot, url: string, payload: object) {
  return request<T>(url, {
    method: "POST", body: JSON.stringify(payload),
    headers: { "Content-Type": "application/json", "X-John-Session": boot.token },
  });
}
export function message(error: unknown) {
  if (error instanceof TypeError || error instanceof SyntaxError)
    return "Cannot reach the local engine. Keep python run.py open, then retry.";
  return error instanceof Error ? error.message : "Could not finish that request. Please retry.";
}
type Load<T> = { url: string; data?: T; error?: string };
export function useData<T>(url: string | null, revision?: number | string) {
  const [value, setValue] = useState<Load<T>>();
  const [rev, setRev] = useState(0);
  useEffect(() => {
    if (!url) return;
    const abort = new AbortController();
    request<T>(url, { signal: abort.signal }).then(
      data => { if (!abort.signal.aborted) setValue({ url, data }); },
      e => { if (!abort.signal.aborted) setValue({ url, error: message(e) }); },
    );
    return () => abort.abort();
  }, [url, revision, rev]);
  const current = value?.url === url ? value : undefined;
  return { data: current?.data, error: current?.error, retry: () => setRev(r => r + 1) };
}
export type Overlay = "start" | "help" | "pick" | "live" | "engine" | "results" | "benchmarks" | null;
export type App = ReturnType<typeof useLocation> & {
  boot: Boot; runs: Run[]; live: Live | null; run?: Run; busy: boolean; offline: boolean;
  covered: boolean;
  show: (o: Overlay) => void; open: (s: SourceRef) => void;
  start: (spec: RunSpec) => Promise<void>; control: (id: string, action: Action) => Promise<void>;
};
export const Workspace = createContext<App | null>(null);
function watchVisibility(changed: () => void) {
  document.addEventListener("visibilitychange", changed);
  return () => document.removeEventListener("visibilitychange", changed);
}

export function usePageVisible() {
  return useSyncExternalStore(watchVisibility, () => !document.hidden, () => false);
}

export function useApp() {
  const value = useContext(Workspace);
  if (!value) throw new Error("Open this tool inside John Crossword");
  return value;
}
