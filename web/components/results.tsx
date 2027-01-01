import {
  ArrowUpRight, BookMarked, Check, ChevronRight, CircleCheck, Download,
  FileArchive, FileCheck2, FileJson, FileText, FlaskConical, GraduationCap,
  Newspaper, Play, ShieldCheck, Target, type LucideIcon,
} from "lucide-react";
import { useState } from "react";
import type { Config, Kind, Pairs, Row, Summary, View } from "@/lib/model";
import { PEOPLE } from "@/lib/model";
import type { Studies } from "@/lib/studies";
import { StudyExplorer } from "./studies";
import { comparison, ComparisonRounds, recordedRounds, type RoundScope } from "./comparison-rounds";
import { Transfer, type TransferResult } from "./transfer";
import { TargetForecast, type TargetReport } from "./target-forecast";
import { VerifyResults } from "./verification";
import { Wording, type WordingReport } from "./wording";
import { href, KIND, n, pct, PERSON, signed, stamp, target, useApp, useData, when } from "@/lib/local";
import { Disclosure, Empty, Fingerprint, ReaderIcon, Remote } from "./ui";

type Receipt = { digest: string; wire_checks: number; replayed_plays: number; attempts: number };
export type Experiment = {
  id: string; kind: Kind; config: Config; plays: number; attempts: number; total: number;
  articles: number; summary: Summary; rows: Row[]; receipt: Receipt | null; send_date: string | null;
  target_forecast?: TargetReport;
};
export type Overview = {
  experiments: Experiment[]; files: string[]; studies?: Studies; transfer?: TransferResult; wording?: boolean;
};

function Visit({ exp, view, name, round }: { exp: Experiment; view: View; name: string; round?: number }) {
  const { show } = useApp();
  return <a href={href(view, { run: exp.id, position: Math.min(round ?? 5, exp.total) })}
    className="text-action" onClick={() => show(null)}>{name}<ArrowUpRight /></a>;
}

function Scores({ item }: { item: Experiment }) {
  const { show } = useApp();
  return <div className="study-scores">
    <div className="study-line">
      <span>Edition</span>
      {PEOPLE.map(p => <span key={p}><ReaderIcon who={p} />{PERSON[p].label}</span>)}
    </div>
    {item.rows.map(row => <a className="study-line" key={row.position}
      href={href("replay", { run: item.id, position: row.position })} onClick={() => show(null)}>
      <span><Play />{when(row.date, "tiny")}</span>
      {PEOPLE.map(p => <span key={p} className={target(row.scores[p]) ? "in" : ""}>
        <span className="sr-only">{PERSON[p].label}{", "}</span>{row.scores[p]}
        {target(row.scores[p]) && <><Check /><span className="sr-only"> in range</span></>}
      </span>)}
      <ChevronRight />
    </a>)}
    <p className="quiet">Select a date to replay it. Checks mark 5 or 6 solves out of 8.</p>
  </div>;
}

function Comparison({ exp }: { exp: Experiment }) {
  const paired = exp.summary.matched!;
  const training = exp.kind === "training";
  const label = training ? "Training" : "Follow-up";
  const creator = training ? "Learning" : "Trained";
  const delta = paired.mean_distance_delta;
  const sides = [paired.adaptive, paired.control];
  return <section className="study-block evaluation" aria-label={label}>
    <div className="between">
      <h3>{training ? <GraduationCap /> : <BookMarked />}{label}</h3>
      <Visit view="learning" exp={exp} name="Inspect" />
    </div>
    <p>{training ? "Both creators started alike. Compare their puzzle choices in rounds 2–5." :
      "Two new dates. Each creator chose puzzles with its rates held fixed."}</p>
    <table className="target-choices" aria-label={label + " puzzle choices"}>
      <thead><tr><th scope="col">Target of 5–6 solves</th><th scope="col">{creator}</th><th scope="col">Fixed control</th></tr></thead>
      <tbody>
        <tr><th scope="row">All three readers in range</th>
          {sides.map((s, i) => <td key={i}>{s.all_in_band} / {paired.pairs}</td>)}</tr>
        <tr><th scope="row">Reader scores in range</th>
          {sides.map((s, i) => <td key={i}>{s.in_band} / {s.plays}</td>)}</tr>
        <tr><th scope="row">Mean words outside 5–6</th>
          {sides.map((s, i) => <td key={i}>{s.mean_distance.toFixed(3)}</td>)}</tr>
      </tbody>
    </table>
    <p className="quiet">{delta === 0 ? "Both creators had the same mean distance per reader." :
      <>With {training ? "learning" : "trained rates"}, the mean gap per reader was{" "}
        <b className={delta < 0 ? "better" : "worse"}>{Math.abs(delta).toFixed(3)} words {delta < 0 ? "smaller" : "larger"}</b>.</>}</p>
    <TargetForecast data={exp.target_forecast} run={exp.id} kind={exp.kind} />
    <Disclosure title={training ? "All five training puzzles" : "Both follow-up puzzles"}>
      <Scores item={exp} />
      <p>The creator came closer on {paired.improved} dates, tied on {paired.tied} and was farther away on {paired.regressed}.</p>
    </Disclosure>
  </section>;
}

function FinalScores({ item }: { item: Experiment }) {
  const { target_forecast: report, rows } = item;
  if (!rows.length) return null;
  const joint = report?.all_in_band ?? rows.filter(row => row.in_band === PEOPLE.length).length;
  const individual = report?.in_band ?? rows.reduce((sum, row) => sum + row.in_band, 0);
  const distance = report?.mean_distance ?? rows.reduce((sum, row) => sum + row.distance, 0) / rows.length;
  return <dl className="target-finals" aria-label="Final puzzle outcomes">
    <div><dt>All three in range</dt><dd>{joint} / {rows.length} <small>puzzles</small></dd></div>
    <div><dt>Scores in range</dt><dd>{individual} / {rows.length * PEOPLE.length} <small>plays</small></dd></div>
    <div><dt>Mean gap from 5–6</dt><dd>{distance.toFixed(3)} <small>words</small></dd></div>
  </dl>;
}

function Evaluation({ data }: { data: Overview }) {
  const { boot } = useApp();
  const end = data.experiments.find(e => e.kind === "finals");
  const last = boot.library.editions.find(row => row.date === end?.rows.at(-1)?.date);
  const learning = data.experiments.find(e => e.kind === "training");
  const audit = data.experiments.find(e => e.kind === "audit");
  return <>
    {end && <section className="study-block evaluation" aria-label="Final puzzles">
      <div className="between">
        <h3><Target />Final puzzles</h3>
        <Visit exp={end} view="runs" name="Final files and sources" />
      </div>
      <FinalScores item={end} />
      <p>All three dates were held out of training. The creator chose every board before the first final play. There were no final control puzzles.</p>
      {last && last.retrieved_at.startsWith(last.date) && <p className="quiet">The last edition covers the start of {when(last.date)} through {stamp(last.retrieved_at, true)}. Later stories are outside the snapshot.</p>}
      {end.send_date === "2027-01-02" && <p className="quiet">Both scheduled inventory checks failed. Early research had exposed some 1 January headlines to the author. The engine first used this edition for the final run.</p>}
      <Scores item={end} />
      <TargetForecast data={end.target_forecast} run={end.id} kind={end.kind} />
    </section>}
    {learning && <Comparison exp={learning} />}
    {audit && <Comparison exp={audit} />}
    {data.transfer && <Transfer value={data.transfer} />}
    <p className="quiet">These results describe three simulated readers. The small number of dates limits what we can infer about future news or human solvers.</p>
  </>;
}

const metrics = {
  distance: { label: "Distance", note: "Mean words outside the 5–6 target per reader. Lower is better." },
  together: { label: "All three", note: "Share of puzzles where all three readers solved 5 or 6 words. Higher is better." },
  error: { label: "Prediction error", note: "Mean squared error using updated and initial rates on the same attempted entries from the learning puzzles. Lower is better." },
} as const;
type Metric = keyof typeof metrics;
const budget = (exp: Experiment) => exp.config.budget === "full" ? "All articles" : `Up to ${exp.config.budget} per topic`;

function Budgets({ suites }: { suites: Experiment[] }) {
  const [metric, change] = useState<Metric>("distance");
  const rounds = recordedRounds(suites[0].summary).filter(round =>
    suites.every(exp => recordedRounds(exp.summary).includes(round)));
  const [scope, set] = useState<RoundScope>({ mode: "matched", round: rounds.at(-1) || 1 });
  const trials = suites.reduce((a, e) => a + e.config.trials, 0);
  const plays = suites.reduce((a, e) => a + e.plays, 0);
  const attempts = suites.reduce((a, e) => a + e.attempts, 0);
  const dates = new Set(suites.flatMap(e => e.config.days));
  function measure(pair: Pick<Pairs, "adaptive" | "control" | "pairs">) {
    const read = (side: "adaptive" | "control") => metric === "together" ? pair[side].all_in_band / pair.pairs :
      metric === "distance" ? pair[side].mean_distance : side === "adaptive" ? pair.adaptive.brier : pair.adaptive.frozen_brier!;
    return [read("adaptive"), read("control")];
  }
  const series = suites.map(exp => ({ exp, values: measure(comparison(exp.summary, scope)!) }));
  const range = scope.mode === "round" ? suites.flatMap(exp =>
    rounds.flatMap(round => measure(comparison(exp.summary, { mode: "round", round })!))) : series.flatMap(s => s.values);
  const max = metric === "together" ? 1 : Math.max(0.001, ...range);
  const context = scope.mode === "matched" ? "Rounds 2–5 only" : scope.mode === "all" ? "All rounds" : `Round ${scope.round} only`;
  return <section className="study-block">
    <h3><FlaskConical />Reading budgets</h3>
    <div className="study-lead"><b>{n(trials)}</b> five-day trials</div>
    <p>{n(dates.size)} dates · {n(plays)} reader plays · {n(attempts)} attempts</p>
    <div className="segment study-measures" role="group" aria-label="Benchmark metric">
      {(Object.keys(metrics) as Metric[]).map(m => <button key={m} aria-pressed={metric === m}
        onClick={() => change(m)}>{metrics[m].label}</button>)}
    </div>
    <ComparisonRounds label="Reading budget" rounds={rounds} scope={scope} set={set} />
    <p className="quiet">{metrics[metric].note} {context}.</p>
    <div aria-live="polite">
      {series.map(({ exp, values }) => <div className="budget-group" key={exp.id}>
        <div className="between">
          <strong>{budget(exp)}</strong>
          <Visit exp={exp} view="learning" name={n(exp.config.trials) + " trials"}
            round={scope.mode === "round" ? scope.round : undefined} />
        </div>
        <p className="quiet">{n(exp.articles)} reports · {n(exp.summary.unique_puzzles!.combined)} distinct puzzles
          <span className="budget-change"> · {metric === "together"
            ? signed((values[0] - values[1]) * 100, 1) + " percentage points"
            : signed(values[0] - values[1], 4)} vs {metric === "error" ? "initial" : "control"}</span>
        </p>
        {values.map((value, i) => <div key={i} className="budget-row">
          <span>{metric === "error" ? (i ? "Initial" : "Updated") : (i ? "Control" : "Learning")}</span>
          <div aria-hidden="true"><i style={{ width: pct(value / max, 4) }} /></div>
          <b>{metric === "together" ? pct(value, 1) : value.toFixed(4)}</b>
        </div>)}
      </div>)}
    </div>
    <p className="quiet">Each trial starts from the same rates. The cap changes both the material readers see and the puzzles the creator can build. Repeating dates tests more choices on the same news.</p>
    <Disclosure title="Counts and settings">
      {suites.map(e => <div key={e.id} className="study-counts">
        <Visit exp={e} view="runs" name={budget(e)} />
        <span>{n(e.total)} puzzle pairs · {n(e.plays)} plays · {n(e.attempts)} attempts</span>
        <span>Seed {e.config.seed} · {e.config.sample_size || "All"} layouts per search · {e.config.refresh
          ? `New search every ${e.config.refresh} trials per block` : "Fixed search"}</span>
      </div>)}
      <p>Identical control choices reuse the same plays. Reused plays are excluded from the totals.</p>
    </Disclosure>
  </section>;
}

function File({ name, icon: Icon, path, label }: { name: string; icon: LucideIcon; path?: string; label?: string }) {
  return <a download href={path || "/api/results/" + name} className="result-file">
    <Icon /><span>{label || name}</span><Download />
  </a>;
}

function Files({ data }: { data: Overview }) {
  const training = data.experiments.find(e => e.kind === "training");
  const finals = data.experiments.find(e => e.kind === "finals");
  const lastDate = finals?.rows.at(-1)?.date;
  const receipts = data.experiments.filter(e => e.receipt);
  const available = new Set(data.files);
  return <>
    {(training || finals) && <section className="study-block">
      <h3><FileCheck2 />Assignment files</h3>
      {finals?.send_date && lastDate && <p>
        Prepared for <strong><time dateTime={finals.send_date}>{when(finals.send_date)}</time> IST</strong>.
        The last puzzle uses <time dateTime={lastDate}>{when(lastDate)}</time> news.
      </p>}
      {available.has("submission.zip") && <a download className="primary result-zip" href="/api/results/submission.zip">
        <FileArchive />Download all five files
      </a>}
      {available.has("one-page.pdf") && <File name="one-page.pdf" label="One-page report · PDF" icon={FileText} />}
      {training && <File name="improvement.md" label="Improvement log · Markdown" icon={FileText}
        path={`/api/runs/${training.id}/improvement.md`} />}
      {finals?.rows.map(r => <File name={`final-${r.position}.json`} key={r.position} icon={FileJson}
        label={`final-${r.position}.json · ${when(r.date)}`}
        path={`/api/runs/${finals.id}/rounds/${r.position}/puzzle.json`} />)}
    </section>}
    {available.has("submission.zip") && <VerifyResults />}
    {!!receipts.length && <section className="study-block">
      <h3><ShieldCheck />Verification records</h3>
      <p>Saved when generated. Every checked board includes all three plays.</p>
      {receipts.map(e => <div key={e.id} className="proof-row">
        <div className="between">
          <strong><CircleCheck />{KIND[e.kind]}</strong>
          <a className="text-action" href={`/api/results/proof-${e.kind}.json`} download>
            <Download />Proof<span className="sr-only"> for {KIND[e.kind]}</span>
          </a>
        </div>
        <small>{e.receipt!.wire_checks} boards · {e.receipt!.replayed_plays} replays · {n(e.receipt!.attempts)} attempts</small>
        <Fingerprint label="Proof digest" text={e.receipt!.digest} />
      </div>)}
      {finals && <p className="quiet">Rebuild the evidence locally with <code>python run.py verify</code>.</p>}
    </section>}
    {available.has("experiment.json") && <File name="experiment.json" label="Frozen settings · JSON" icon={FileJson} />}
    {available.has("date_decision.json") && <File name="date_decision.json" label="Date selection · JSON" icon={Newspaper} />}
    {available.has("report_receipt.json") && <File name="report_receipt.json" label="Report verification · JSON" icon={FileCheck2} />}
  </>;
}

function Contents({ data }: { data: Overview }) {
  const wording = useData<WordingReport>(data.wording ? "/api/results/wording.json" : null);
  const suites = data.experiments.filter(e => e.kind === "suite").sort((a, b) => {
    const size = (e: Experiment) => e.config.budget === "full" ? Infinity : Number(e.config.budget);
    return size(a) - size(b);
  });
  const pages = [
    { name: "Evaluation", visible: data.experiments.some(e => e.kind !== "suite"), view: <Evaluation data={data} /> },
    { name: "Benchmarks", visible: suites.length > 0, view: <Budgets suites={suites} /> },
    { name: "Studies", visible: !!data.studies, view: data.studies && <StudyExplorer value={data.studies} /> },
    { name: "Wording", visible: !!data.wording, view: <Remote value={wording} pending="Reading saved wording reviews…">
      {report => <Wording data={report} />}
    </Remote> },
    { name: "Files", visible: data.files.length > 0 || data.experiments.some(e => e.kind === "training"), view: <Files data={data} /> },
  ].filter(t => t.visible);
  const [index, select] = useState(0);
  if (!pages.length) return <Empty icon={FlaskConical}>No included results are available in this checkout.</Empty>;
  return <div className="study">
    {pages.length > 1 && <div className="segment study-tabs" role="group" aria-label="Included results">
      {pages.map(({ name }, i) => <button key={name} aria-pressed={i === index} onClick={() => select(i)}>{name}</button>)}
    </div>}
    <div key={index} className="study-section">{pages[index].view}</div>
  </div>;
}

export function Results() {
  const data = useData<Overview>("/api/results");
  return <Remote value={data} pending="Reading included results…">{value => <Contents data={value} />}</Remote>;
}
