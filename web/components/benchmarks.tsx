import {
  ArrowLeft, ArrowRight, ArrowUpRight, BookOpenCheck, ChartNoAxesCombined, ChevronDown, Database,
  Download, FileJson, FlaskConical, History, ListChecks, Search, SearchX, X,
} from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { duration, href, human, n, stamp, useApp, useData, when } from "@/lib/local";
import type { Page, Scores } from "@/lib/model";
import { Disclosure, Empty, Fingerprint, IconButton, Pager, Problem, Remote, ScoreTriplet } from "./ui";
import { Checkpoints } from "./checkpoints";

const kinds = {
  run: ["Runs", History],
  study: ["Studies", FlaskConical],
  evidence: ["Evidence", BookOpenCheck],
  verification: ["Checks", ListChecks],
} as const;
type Kind = keyof typeof kinds;
const origins: Record<string, string> = {
  baseline: "A · Original", wording: "B · Revised wording", registered: "C · Registered engine",
  "browser-smoke": "Browser test", development: "Development", dashboard: "Dashboard",
  command: "Terminal", import: "Imported", local: "Local",
};
type Entry = {
  id: string; family: Kind; name: string; latest: number; first: number; checkpoints: number; state?: number;
  time: string; recorded: string; updated?: string; revision?: string; status: string; origin?: string; journal_id?: string;
  config?: { kind: string; trials: number; budget: string; days: string[]; seed: number };
  through?: number; total?: number; plays?: number; attempts?: number; elapsed?: number;
  elapsed_seconds?: number; pass_name?: string; phase?: string; budget?: string; mode?: string;
};
type Overview = {
  items: Entry[]; counts: Partial<Record<Kind, number>>; totals: { through: number; plays: number; attempts: number };
  digest: string; bytes: number; events: number; browser: number; warning?: string;
};
type Event = { data: Record<string, unknown>; event: string; digest: string; recorded_at: string; sequence: number };
type Values = [number, number, number];
type Row = [number, number, string, Values, Values | null, boolean | null, number, number,
  number, number | null, number | null, number | null, string];

const url = "/api/benchmarks";
const friendly = (s: string) => human(s.replaceAll("-", " "));
const scores = ([sports_fan, entertainment_fan, current_affairs_fan]: Values): Scores =>
  ({ sports_fan, entertainment_fan, current_affairs_fan });
function title(e: Entry) {
  const cfg = e.config;
  if (cfg?.kind === "suite")
    return `${n(cfg.trials)} trials · ${cfg.budget === "full" ? "all news" : cfg.budget + " per topic"}`;
  if (cfg?.kind === "practice") return "Practice · " + when(cfg.days[0], "tiny");
  if (e.name === "unittest") return "Python tests";
  if (e.name === "playwright") return "Browser tests";
  return friendly(e.name);
}
function notes(e: Entry) {
  if (e.origin) return `${origins[e.origin] || friendly(e.origin)} · ${stamp(e.time)}`;
  return [e.revision, e.pass_name, e.phase, e.budget, e.mode, `Entry ${n(e.latest)}`].filter(Boolean).join(" · ");
}
function keyValue(value: unknown) {
  if (value === null) return "Not recorded";
  if (typeof value === "boolean") return value ? "Yes" : "No";
  if (typeof value === "number") return value.toLocaleString("en-US", { maximumSignificantDigits: 17 });
  return String(value);
}

function Fields({ value }: { value: object }) {
  const rows = Object.entries(value);
  const scalar = rows.filter(([, v]) => !v || typeof v !== "object");
  const groups = rows.filter(([, v]) => v && typeof v === "object");
  return <>
    {scalar.length > 0 && <dl className="record-fields">{scalar.map(([k, v]) =>
      <div key={k}><dt>{Array.isArray(value) ? Number(k) + 1 : human(k)}</dt><dd>{keyValue(v)}</dd></div>)}</dl>}
    {groups.map(([k, v]) => <Group name={Array.isArray(value) ? `Item ${Number(k) + 1}` : human(k)} value={v} key={k} />)}
    {!rows.length && <p className="quiet">No values were recorded for this field.</p>}
  </>;
}
function Group({ name, value }: { name: string; value: object }) {
  const [open, expand] = useState(false);
  return <details className="record-group" onToggle={e => expand(e.currentTarget.open)}>
    <summary>{name}{Array.isArray(value) && ` (${n(value.length)})`}<ChevronDown /></summary>
    {open && <div><Fields value={value} /></div>}
  </details>;
}

function SavedEvent({ seq }: { seq: number }) {
  const query = useData<Event>(`${url}/${seq}?format=display`);
  return <Remote value={query}>{result => <div className="record-data">
    <div className="between"><strong>{friendly(result.event)} · #{n(result.sequence)}</strong>
      <a className="text-action" download href={`${url}/${seq}.json`}><FileJson />Save entry</a>
    </div>
    <p className="quiet">Logged {stamp(result.recorded_at)}</p>
    <Fields value={result.data} />
    <Fingerprint label="Event SHA-256" text={result.digest} />
  </div>}</Remote>;
}

function DailyResults({ entry }: { entry: Entry }) {
  const { show } = useApp();
  const [offset, page] = useState(0);
  const size = 10;
  const query = useData<Page<Row> & { replay?: string }>(
    `${url}/${entry.id}/rounds?offset=${offset}&limit=${size}&replay=1`, entry.through);
  const total = entry.through!;
  const paired = entry.config?.kind !== "practice" && entry.config?.kind !== "finals";
  return <section className="record-results">
    <h3><ChartNoAxesCombined />Scores by puzzle</h3>
    <p className="quiet">Sports, entertainment and current affairs, in that order. Green marks five or six solves.</p>
    {total > size && <form className="jump" onSubmit={e => {
      e.preventDefault(); page(Number(new FormData(e.currentTarget).get("position")) - 1);
    }}>
      <label>Jump to puzzle<input type="number" name="position" min="1" max={total} required
        key={offset} defaultValue={offset + 1} /></label>
      <span>of {n(total)}</span><button className="small-button">Go<ArrowRight /></button>
    </form>}
    <Remote value={query}>{result => <>
      <div className="archive-scores" data-comparison={paired}>
        <div className="archive-columns"><span>Puzzle</span><span>{paired ? "Learning" : "Solves"}</span>{paired && <span>Fixed</span>}</div>
        {result.items.map((row, index) => <details key={offset + index}>
          <summary>
            <span>#{n(offset + index + 1)}<small>{when(row[2], "tiny")}</small></span>
            <ScoreTriplet scores={scores(row[3])} />
            {row[4] && <ScoreTriplet scores={scores(row[4])} />}<ChevronDown />
          </summary>
          <dl className="record-fields">
            {entry.config?.kind === "suite" && <div><dt>Trial · round</dt><dd>{n(row[0])} · {row[1]}</dd></div>}
            <div><dt>Plays · attempts</dt><dd>{row[6]} · {row[7]}</dd></div>
            {row[5] !== null && <div><dt>Choice changed</dt><dd>{keyValue(row[5])}</dd></div>}
            <div><dt>Stopped · early · skipped</dt><dd>{row[8]} · {row[9] ?? "–"} · {row[10] ?? "–"}</dd></div>
            {row[11] != null && <div><dt>Layout seed</dt><dd>{row[11]}</dd></div>}
            <div><dt>Choice prefix</dt><dd><code>{row[12]}</code></dd></div>
          </dl>
          {result.replay && <div className="archive-open">
            <a className="text-action" href={href("replay", { run: result.replay, position: result.offset + index + 1 })}
              onClick={() => show(null)}>{row[4] ? "Replay learning" : "Replay puzzle"}<ArrowUpRight /></a>
            {row[4] && <a className="text-action" onClick={() => show(null)}
              href={href("replay", { run: result.replay, position: result.offset + index + 1, control: true })}>
              Replay fixed<ArrowUpRight /></a>}
          </div>}
        </details>)}
      </div>
      <Pager offset={offset} limit={size} total={result.total} onChange={page} />
    </>}</Remote>
  </section>;
}

function EntryDetails({ entry, close, back }: { entry: Entry; close: () => void; back: string }) {
  const button = useRef<HTMLButtonElement>(null);
  useEffect(() => { button.current?.focus(); button.current?.closest(".sheet-body")?.scrollTo(0, 0); }, []);
  const seconds = entry.elapsed ?? entry.elapsed_seconds;
  return <div className="archive-detail">
    <button ref={button} className="text-action" type="button" onClick={close}><ArrowLeft />Back to {back}</button>
    <div><h3>{title(entry)}</h3><p className="quiet">{notes(entry)}</p></div>
    {entry.family === "run" ? <>
      <dl className="facts">
        <div><dt>Puzzles</dt><dd>{n(entry.through!)} / {n(entry.total!)}</dd></div>
        <div><dt>Status</dt><dd>{friendly(entry.status)}</dd></div>
        <div><dt>Reader plays</dt><dd>{n(entry.plays!)}</dd></div>
        <div><dt>Attempts</dt><dd>{n(entry.attempts!)}</dd></div>
        {entry.status === "completed" && seconds != null && <div><dt>Run time</dt><dd>{duration(seconds)}</dd></div>}
        <div><dt>{entry.status === "completed" && entry.updated ? "Finished" : "Logged"}</dt>
          <dd>{stamp(entry.status === "completed" && entry.updated ? entry.updated : entry.recorded)}</dd></div>
      </dl>
      {entry.checkpoints > 1 && <Checkpoints first={entry.first} latest={entry.latest} count={entry.checkpoints} run>
        {seq => <SavedEvent key={seq} seq={seq} />}
      </Checkpoints>}
      {entry.through! > 0 && <DailyResults entry={entry} />}
      <Disclosure title="Inputs and run ID"><SavedEvent seq={entry.first} /></Disclosure>
      {entry.state && <Disclosure title={entry.status === "completed" ? "Complete results" : "Last status change"}>
        <SavedEvent seq={entry.state} />
      </Disclosure>}
    </> : entry.checkpoints > 1 ?
      <Checkpoints first={entry.first} latest={entry.latest} count={entry.checkpoints} run={false}>
        {seq => <SavedEvent key={seq} seq={seq} />}
      </Checkpoints> : <SavedEvent seq={entry.latest} />}
  </div>;
}

function Browser({ log }: { log: Overview }) {
  const [kind, filter] = useState<Kind>("run");
  const [search, find] = useState("");
  const [offset, page] = useState(0);
  const [chosen, select] = useState<Entry>();
  const size = 8;
  const selected = chosen && (log.items.find(r => r.id === chosen.id) || chosen);
  const matches = log.items.filter(r => r.family === kind).filter(r => {
    const text = [title(r), notes(r), r.name, r.origin, r.status, r.journal_id, r.id,
      r.config?.days.join(" "), r.config?.budget, r.config?.trials, r.latest].join(" ").toLowerCase();
    return search.toLowerCase().trim().split(/\s+/).every(word => text.includes(word));
  });
  const returnTo = useRef<string>("");
  useEffect(() => {
    if (!chosen && returnTo.current) {
      document.getElementById(returnTo.current)?.focus();
      returnTo.current = "";
    }
  }, [chosen]);
  if (selected) return <EntryDetails key={selected.id} entry={selected} close={() => select(undefined)}
    back={kinds[kind][0].toLowerCase()} />;
  return <div className="archive">
    <div>
      <div className="between"><h3><Database />All recorded runs</h3>
        <a className="text-action" href={url + ".json"} download><Download />JSON · {(log.bytes / 1e6).toFixed(1)} MB</a></div>
      <dl className="archive-totals">
        <div><dt>Puzzle rows</dt><dd>{n(log.totals.through)}</dd></div>
        <div><dt>Reader plays</dt><dd>{n(log.totals.plays)}</dd></div>
        <div><dt>Attempts</dt><dd>{n(log.totals.attempts)}</dd></div>
      </dl>
      <p className="quiet">Includes past revisions and {n(log.browser)} browser test plays. Studies and rechecks have separate counts.</p>
    </div>
    <div className="archive-choices" role="group" aria-label="Benchmark category">
      {(Object.keys(kinds) as Kind[]).map(key => {
        const [name, Icon] = kinds[key];
        return <button type="button" key={key} aria-pressed={kind === key}
          onClick={() => { filter(key); find(""); page(0); }}>
          <Icon />{name}<span>{n(log.counts[key] ?? 0)}</span>
        </button>;
      })}
    </div>
    <div>
      <div className="archive-filter"><Search />
        <input type="search" aria-label="Search benchmark log" value={search} placeholder="Search by name, date or run ID"
          maxLength={100} onChange={e => { find(e.target.value); page(0); }} />
        {search && <IconButton icon={X} label="Clear search" onClick={() => { find(""); page(0); }} />}
      </div>
      {!matches.length && <Empty icon={SearchX}>No matching {kinds[kind][0].toLowerCase()}.</Empty>}
      <ul className="archive-list">
        {matches.slice(offset, offset + size).map(r => <li key={r.id}>
          <button type="button" id={`logged-${r.first}`} onClick={e => { returnTo.current = e.currentTarget.id; select(r); }}>
            <span><strong>{title(r)}</strong><small>{notes(r)}</small></span>
            <span className={`archive-state ${r.status === "failed" ? "bad" : ""}`}>{friendly(r.status)}
              {r.through != null && <small>{n(r.through)}{r.through !== r.total && ` / ${n(r.total!)}`} {r.total === 1 ? "row" : "rows"}</small>}</span>
            <ArrowRight />
          </button>
        </li>)}
      </ul>
      <Pager offset={offset} limit={size} total={matches.length} onChange={page} />
    </div>
    <Fingerprint label={`${n(log.events)} entries · SHA-256`} text={log.digest} />
  </div>;
}

export function Benchmarks() {
  const [tick, refresh] = useState(0);
  const query = useData<Overview>(url, tick);
  useEffect(() => {
    if (!query.data) return;
    const timer = setTimeout(() => refresh(t => t + 1), 2700);
    return () => clearTimeout(timer);
  }, [query.data]);
  return <Remote value={query} pending="Checking the saved benchmark history…">{log => <>
    {log.warning && <Problem>{log.warning}</Problem>}
    <Browser log={log} />
  </>}</Remote>;
}
