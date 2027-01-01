import {
  ArrowRight, ArrowUpRight, BookOpen, ChartNoAxesCombined, ChevronDown, Download, FileCheck2,
  FileJson, FileSpreadsheet, History, ListFilter, Play, Plus, RefreshCcw, SearchX, SquarePen, ClipboardCheck, Database,
} from "lucide-react";
import { useState, type FormEvent } from "react";
import type { Manifest, Page, Row, Run, RunDetail } from "@/lib/model";
import { active, canResume, duration, go, hasControl, href, label, message, n, pct, runDate, runTitle, signed, stamp, STATUS, useApp, useData, when } from "@/lib/local";
import { Slider, validInteger } from "./range";
import { ScoreBands } from "./run-profile";
import {
  Disclosure, Empty, Fingerprint, OpenLink, Pager, Problem, Remote, ScoreTriplet, Select,
} from "./ui";

function choosePosition(run: Run) {
  return Math.max(1, Math.min(run.done, run.kind === "training" ? 5 : 1));
}

export function Picker() {
  const { runs, mark, show, view } = useApp();
  const completed = runs.filter(r => r.done > 0 && !r.unavailable);
  const [id, select] = useState(completed.find(x => x.id === mark.run)?.id || completed[0]?.id || "");
  const run = completed.find(x => x.id === id);
  const play = view === "play";
  function choose(at: number) {
    go(view, { run: id, position: at, control: mark.control && hasControl(run) }); show(null);
  }
  return <div className="form-stack">
    <label className="field">Saved run
      <Select value={id} onChange={e => select(e.target.value)}>
        {completed.map(r => <option key={r.id} value={r.id}>{runTitle(r)}</option>)}
      </Select>
    </label>
    {run && <PickerRows key={id} run={run} pick={choose} hideScores={play} />}
    <button className="text-action" onClick={() => { go("runs", { run: id, position: 1 }); show(null); }}>
      <History />Browse run history<ArrowUpRight />
    </button>
  </div>;
}
function Jump({ run, pick }: { run: Run; pick: (p: number) => void }) {
  const { mark } = useApp();
  const [value, set] = useState(String(run.id === mark.run ? Math.min(mark.position, run.done) : 1));
  const at = Number(value);
  const valid = validInteger(value, 1, run.done);
  const date = valid && runDate(run, at);
  const context = [date && when(date, "tiny"),
    run.kind === "suite" && valid && `Trial ${n(Math.ceil(at / 5))} · Round ${(at - 1) % 5 + 1}`].filter(Boolean).join(" · ");
  return <form className="puzzle-jump" onSubmit={(e: FormEvent) => { e.preventDefault(); if (valid) pick(at); }}>
    <div className="jump">
      <label>Jump to puzzle<input type="number" min={1} max={run.done} required value={value}
        aria-invalid={!valid} onChange={e => set(e.target.value)} /></label>
      <span>of {n(run.done)}</span><button type="submit" disabled={!valid} className="small-button">Go<ArrowRight /></button>
    </div>
    <div className="jump-preview">
      <Slider label="Saved puzzle number" min={1} max={run.done} value={at}
        valueText={valid ? `Puzzle ${n(at)} of ${n(run.done)} · ${context}` : undefined} onChange={v => set(String(v))} />
      <span className={!valid ? "wrong" : ""}>{valid ? context : `Enter 1 to ${n(run.done)}`}</span>
    </div>
  </form>;
}
function PickerRows({ run, pick, hideScores }: { run: Run; pick: (a: number) => void; hideScores: boolean }) {
  const { mark } = useApp();
  const [offset, move] = useState(mark.run === run.id ? 10 * Math.floor((mark.position - 1) / 10) : 0);
  const query = useData<Page<Row>>(`/api/runs/${run.id}/rounds?offset=${offset}&limit=10`, run.done);
  return <>
    {run.done > 10 && <Jump run={run} pick={pick} />}
    <Remote value={query}>{page => <div className="list-pick">
      {page.items.map(row => <button className="picker-row" key={row.position}
        aria-current={run.id === mark.run && row.position === mark.position ? "true" : undefined}
        onClick={() => pick(row.position)}>
        <span><strong>{when(row.date)}</strong>
          {run.kind === "suite" ? `Trial ${n(row.trial)} · Round ${row.round}` :
            run.kind === "training" ? `Round ${row.round}` : `Puzzle ${row.position}`}</span>
        {!hideScores && <ScoreTriplet labels scores={row.scores} />}<ArrowRight />
      </button>)}
      <Pager offset={offset} limit={10} total={page.total} onChange={move} />
    </div>}</Remote>
  </>;
}

function Index({ runs, selected }: { runs: Run[]; selected: string }) {
  const [filter, set] = useState("all");
  const [limit, more] = useState(10);
  const found = runs.filter(r => filter === "all" || (filter === "open" ? canResume(r) || active(r.status) : r.source === filter));
  const choices = found.slice(0, limit);
  const selectedRun = found.find(r => r.id === selected);
  if (selectedRun && !choices.includes(selectedRun)) choices.unshift(selectedRun);
  return <aside className="run-list">
    <div className="between">
      <h2>History <span>{n(runs.length)}</span></h2>
      <Select aria-label="Filter runs" value={filter} onChange={e => { set(e.target.value); more(10); }}>
        <option value="all">All runs</option><option value="reference">Included</option>
        <option value="local">Local</option><option value="open">Unfinished</option>
      </Select>
    </div>
    <div className="run-cards">
      {choices.map(r => <a key={r.id} className="run-link" href={href("runs", { run: r.id, position: choosePosition(r) })}
        aria-current={selected === r.id ? "true" : undefined}>
        <span className="run-origin">{r.source === "reference" ? "Included" : stamp(r.created)}
          <span className={`status ${r.status}`}>{STATUS[r.status]}</span></span>
        <strong>{label(r)}{r.unavailable && " · Earlier revision"}</strong>
        <span>{n(r.done)} / {n(r.total)} {r.total === 1 ? "puzzle" : "puzzles"} · {n(r.plays)} plays</span>
      </a>)}
    </div>
    {found.length > limit && <button className="text-action" onClick={() => more(limit + 10)}>Show more<ChevronDown /></button>}
    {!found.length && <Empty icon={SearchX} action={<button type="button" className="small-button" onClick={() => set("all")}>Clear filter</button>}>No runs match this filter.</Empty>}
  </aside>;
}

function RunRows({ run }: { run: RunDetail }) {
  const [day, setDay] = useState("");
  const [outcome, setResult] = useState("all");
  const [turn, setTurn] = useState("");
  const [offset, setOffset] = useState(0);
  const limit = 15;
  const canCompare = ["training", "suite", "audit"].includes(run.kind);
  const query = new URLSearchParams({ offset: String(offset), limit: String(limit), outcome, day, round: turn });
  const value = useData<Page<Row>>(`/api/runs/${run.id}/rounds?${query}`, run.done);
  function reset() { setDay(""); setResult("all"); setTurn(""); setOffset(0); }
  function pick(at: number) { go("replay", { run: run.id, position: at }); }
  return <section className="run-results">
    <div className="between"><h3>Saved puzzles</h3>
      {run.done > limit && <Jump run={run} pick={pick} />}</div>
    {run.done > 1 && <div className="filters">
      <ListFilter />
      <Select aria-label="Filter by date" value={day} onChange={e => { setDay(e.target.value); setOffset(0); }}>
        <option value="">All dates</option>
        {run.config.days.map(d => <option value={d} key={d}>{when(d, "tiny")}</option>)}
      </Select>
      {run.kind === "suite" && <Select aria-label="Filter by round" value={turn} onChange={e => { setTurn(e.target.value); setOffset(0); }}>
        <option value="">All rounds</option>
        {[1, 2, 3, 4, 5].map(v => <option key={v} value={v}>Round {v}</option>)}
      </Select>}
      <Select aria-label="Filter by outcome" value={outcome} onChange={e => { setResult(e.target.value); setOffset(0); }}>
        <option value="all">All outcomes</option><option value="target">All in target</option>
        <option value="outside">Outside target</option>
        {canCompare && <><option value="better">Learning helped</option><option value="same">Tied control</option>
          <option value="worse">Learning hurt</option></>}
      </Select>
      {(day || turn || outcome !== "all") && <button className="text-action" onClick={reset}>Clear</button>}
    </div>}
    <Remote value={value}>{page => <>
      {!page.total ? <Empty icon={SearchX} action={<button className="small-button" onClick={reset}>Clear filters</button>}>No puzzles match these filters.</Empty> :
        <div className={`result-table ${canCompare ? "paired" : ""}`}>
          <div className="result-head"><span>Date</span><span>Scores</span>
            {canCompare && <><span>Control</span><span>Δ distance</span></>}
          </div>
          {page.items.map(row => {
            const m = { run: run.id, position: row.position };
            return <div className="result-item" key={row.position}>
              <a href={href("replay", m)} className="result-row">
                <span><strong>{when(row.date, "tiny")}</strong>
                  {run.kind === "suite" ? `T${n(row.trial)} · R${row.round}` : `#${row.position}`}</span>
                <ScoreTriplet scores={row.scores} />
                {canCompare && row.control_scores && <ScoreTriplet scores={row.control_scores} />}
                {canCompare && row.delta !== null && <span className={row.delta < 0 ? "better" : row.delta > 0 ? "worse" : ""}>{signed(row.delta)}</span>}
                <ArrowUpRight />
              </a>
              <a className="icon-button" href={href("play", m)} aria-label={`Play puzzle ${row.position}`} title="Play yourself"><SquarePen /></a>
            </div>;
          })}
          <p className="quiet">Scores in sports, entertainment and current affairs order. Green marks 5–6 solves.{canCompare && " A negative change in average distance favors learning."}</p>
        </div>}
      <Pager offset={offset} limit={limit} total={page.total} onChange={setOffset} />
    </>}</Remote>
  </section>;
}

export function Inputs({ item, run }: { item: Manifest; run: string }) {
  const { mark } = useApp();
  const origin = mark.run === run ? mark : { run, position: 1 };
  return <div className="input-line">
    <div className="between"><strong>{when(item.date)}</strong>
      <OpenLink href={href("news", origin, item.date)}>Read {n(item.article_ids.length)} articles</OpenLink></div>
    <p>{n(item.answers.length)} answers · {n(item.pool.layout_count)} layouts · {n(item.pool.combination_count)} clue sets · Grid seed {item.layout_seed}</p>
    {item.reuse && <p className="notice">No valid layout in {n(item.reuse.failure.total_nodes)} search nodes. Both creators used the original pool from seed {item.reuse.source_seed}.</p>}
    {item.fallback && <p className="notice">Limited coverage. The regular pool had no eligible puzzle. The creator kept {3 - item.fallback.tier.missing_topics} core topics and allowed up to {item.fallback.tier.gap_limit} fill-in clues.</p>}
    <Fingerprint text={item.digest} label="Manifest" />
  </div>;
}

function RunBody({ run }: { run: RunDetail }) {
  const { live, busy, control, show, mark } = useApp();
  const m = { run: run.id, position: Math.min(run.done, mark.position) || 1 };
  const [error, set] = useState("");
  const now = live && live.id === run.id && active(live.status) ? live : null;
  const base = `/api/runs/${run.id}/`;
  const summary = run.summary;
  const canDownload = run.status === "completed";
  async function resume() {
    set("");
    try { await control(run.id, "resume"); } catch (e) { set(message(e)); }
  }
  return <div className="run-detail">
    <div className="between">
      <h2>{label(run)}</h2>
      <span className={`status ${run.status}`}>{STATUS[run.status]}</span>
    </div>
    <div className="quiet run-date">{run.source === "local" ? "Local run" : "Included result"} · {stamp(run.created)} · {duration(now?.elapsed ?? run.elapsed)}</div>
    <div className="run-numbers">
      <span><b>{n(now?.done ?? run.done)} / {n(run.total)}</b> {run.kind === "training" ? "learning rounds" : run.total === 1 ? "puzzle" : "puzzles"}</span>
      <span><b>{n(now?.plays ?? run.plays)}</b> reader plays</span>
      <span><b>{n(now?.attempts ?? run.attempts)}</b> attempts</span>
    </div>
    {(error || run.error) && <Problem>{error || run.error}</Problem>}
    {run.unavailable && <p className="notice">This run used a different engine or news edition. Its records are still here.
      To replay or continue, open the repository revision that made it.</p>}
    <div className="button-row">
      {now && <button className="primary" onClick={() => show("live")}>Live progress<ArrowRight /></button>}
      {canResume(run) && <button className="secondary" disabled={busy} onClick={resume}><RefreshCcw />Resume</button>}
      {run.done > 0 && !run.unavailable && <>
        <a className="secondary" href={href("replay", m)}><Play />Replay puzzle</a>
        <a className="text-action" href={href("learning", m)}><ChartNoAxesCombined />Learning results</a>
      </>}
    </div>
    {summary?.unique_puzzles && <p className="quiet">
      {n(summary.unique_puzzles.combined)} distinct puzzles on {summary.dates?.length} dates. {n(summary.reused_plays || 0)} identical control plays reused.
      {summary.adaptive && ` ${pct(summary.adaptive.in_band_rate, 1)} of learning plays reached the target.`}
    </p>}
    {run.kind === "suite" && summary?.personas && <ScoreBands readers={summary.personas} />}
    <Disclosure title="Run settings and data">
      <dl className="facts">
        <div><dt>Budget per topic</dt><dd>{run.config.budget === "full" ? "All articles" : run.config.budget}</dd></div>
        <div><dt>Seed</dt><dd>{run.config.seed}</dd></div>
        <div><dt>Layout sample</dt><dd>{run.config.sample_size || "All"}</dd></div>
        {run.kind === "suite" && <div><dt>Trials per grid search</dt><dd>{run.config.refresh || "Fixed"}</dd></div>}
        <div><dt>Reader</dt><dd>{run.kind === "suite" ? "Pre-indexed" : "Isolated"}</dd></div>
      </dl>
      <p className="quiet">Run ID <code>{run.id}</code></p>
      <Fingerprint label="Engine and inputs" text={run.identity} />
      {run.digest && <Fingerprint label="Report" text={run.digest} />}
      {(summary?.construction?.cycles || 0) > 1 && <p className="quiet">These are the first searches for each date. Open Learning to see the exact search for a selected puzzle.</p>}
      {run.manifests && !run.unavailable && Object.values(run.manifests).map(d => <Inputs key={d.date} run={run.id} item={d} />)}
      {run.manifests && !run.unavailable && <a href={href("news", m, run.config.days[0])} className="text-action"><BookOpen />Explore the first date</a>}
    </Disclosure>
    {run.done > 0 && <>
      <Disclosure title="Export results">
        <div className="download-list">
          <a href={base + "summary.json"} download><Download />Summary and manifests</a>
          <a href={base + "rounds.csv"} download><FileSpreadsheet />All completed rows (CSV)</a>
          {canDownload && run.kind !== "suite" && <a href={base + "report.json"} download><FileJson />Complete report</a>}
          {canDownload && run.kind === "training" && <a href={base + "improvement.md"} download><FileCheck2 />Improvement log</a>}
          {canDownload && run.kind === "finals" && [1, 2, 3].map(i =>
            <a key={i} href={base + `rounds/${i}/puzzle.json`} download><FileJson />final-{i}.json</a>)}
        </div>
      </Disclosure>
      {!run.unavailable && <RunRows run={run} />}
    </>}
  </div>;
}

export function Runs() {
  const { runs, mark, run, busy, show } = useApp();
  const result = useData<RunDetail>(`/api/runs/${mark.run}`, run?.updated);
  const local = runs.filter(r => r.source === "local");
  const trials = runs.filter(r => r.source === "reference" && r.kind === "suite")
    .reduce((sum, run) => sum + run.config.trials, 0);
  const total = (items: Run[], key: "done" | "plays") => n(items.reduce((sum, r) => sum + r[key], 0));
  return <>
    <div className="section-head">
      <h1>Run history</h1>
      <div className="run-totals">
        <button className="text-action" onClick={() => show("benchmarks")}><Database />Benchmark log</button>
        {local.length > 0 && <span className="quiet">{total(local, "done")} local {total(local, "done") === "1" ? "puzzle" : "puzzles"} · {total(local, "plays")} local plays</span>}
        {trials > 0 && <button className="text-action" onClick={() => show("results")}>
          <ClipboardCheck />Results from {n(trials)} included trials
        </button>}
      </div>
    </div>
    <div className="split-view">
      <Index runs={runs} selected={mark.run} />
      <Remote value={result}>{item => <RunBody run={item} />}</Remote>
    </div>
    <div className="below-links"><button className="text-action" onClick={() => show(busy ? "live" : "start")}>
      {busy ? <>View live progress<ArrowRight /></> : <><Plus />Start a run</>}
    </button></div>
  </>;
}
