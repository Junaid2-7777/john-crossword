import {
  AlertCircle, ArrowRight, ArrowUpRight, CalendarDays, Check, ChevronRight, CircleCheck,
  Clock3, FlaskConical, GraduationCap, Grid2X2, Pause, Play, Square, X,
} from "lucide-react";
import { useState, type FormEvent } from "react";
import type { Action, Budget, Day, Live, RunSpec } from "@/lib/model";
import { PEOPLE, TOPICS } from "@/lib/model";
import {
  active, duration, go, href, KIND, message, n, pct, PERSON, STATUS, target, TOPIC, useApp, when,
} from "@/lib/local";
import { IntegerRange, validInteger } from "./range";
import { ScoreBands } from "./run-profile";
import { Disclosure, IconButton, Loading, Problem, ScoreTriplet, Select } from "./ui";

function ArticlePlan({ days, budget }: { days: Day[]; budget: Budget }) {
  const cap = budget === "full" ? Infinity : Number(budget);
  const groups = TOPICS.map(topic => ({
    topic, count: days.reduce((sum, day) => sum + Math.min(day.counts[topic], cap), 0),
  }));
  const total = groups.reduce((sum, group) => sum + group.count, 0);
  return <div className="article-plan" role="group" aria-label="Articles by topic">
    <div className="between">
      <strong>{n(total)} articles</strong>
      <span><CalendarDays />{n(days.length)} {days.length === 1 ? "date" : "dates"}</span>
    </div>
    <div className="topic-proportions" aria-hidden="true">
      {groups.map(({ topic, count }) => <i key={topic} className={`topic-${topic}`}
        style={{ width: total ? `${100 * count / total}%` : "0%" }} />)}
    </div>
    <div className="topic-counts">{groups.map(({ topic, count }) =>
      <span key={topic} className={`topic-${topic}`}><i />{TOPIC[topic]} <b>{n(count)}</b></span>)}</div>
  </div>;
}

function TrainingDates({ days }: { days: Day[] }) {
  const peak = Math.max(1, ...days.map(d => d.articles));
  return <div className="training-dates" role="group" aria-label="Article counts by training round">
    <div className="between"><strong>Training dates</strong><span>Articles</span></div>
    {days.map((d, index) => <div className="training-day" key={d.date}>
      <span>Round {index + 1}</span><b>{when(d.date, "tiny")}</b>
      <span className="day-meter">
        {TOPICS.map(topic => <i key={topic} className={`topic-${topic}`}
          title={`${TOPIC[topic]} · ${n(d.counts[topic])}`}
          style={{ width: `${100 * d.counts[topic] / peak}%` }}>
          <span className="sr-only">{TOPIC[topic]} {n(d.counts[topic])} </span>
        </i>)}
      </span>
      <b>{n(d.articles)}</b>
    </div>)}
  </div>;
}

export function Start() {
  const { boot: { library, rules }, start, busy, live } = useApp();
  const options = [
    { id: "training", title: "Training", icon: GraduationCap, available: rules.training_available },
    { id: "suite", title: "Benchmark", icon: FlaskConical, available: library.blocks.length > 0 },
    { id: "practice", title: "One puzzle", icon: Grid2X2, available: true },
  ] as const;
  const [kind, choose] = useState<RunSpec["kind"]>(options.find(opt => opt.available)!.id);
  const days = library.editions.filter(e => e.group === "practice");
  const [day, pick] = useState(days.at(-1)?.date || "");
  const [block, group] = useState("all");
  const [trials, setTrials] = useState("100");
  const [seed, setSeed] = useState("0");
  const [refresh, setRefresh] = useState("25");
  const [size, setSize] = useState(String(Math.min(16, library.settings.layout_limit)));
  const [budget, cap] = useState<Budget>("full");
  const [error, setError] = useState("");
  const [pending, submitting] = useState(false);
  const suite = kind === "suite";
  const train = kind === "training";
  const chosen = train ? library.editions.filter(e => e.group === "training") :
    suite ? days.filter(e => library.blocks.some((b, i) => (block === "all" ? i < Number(trials) : b[0] === block) && b.includes(e.date))) :
      days.filter(e => e.date === day);
  const total = suite ? Number(trials) * 5 : train ? 5 : 1;
  const validCount = !suite || validInteger(trials, 1, rules.max_trials);
  const validSeed = validInteger(seed, 0, rules.max_seed);
  const validSize = validInteger(size, 1, library.settings.layout_limit);
  const validRefresh = !suite || validInteger(refresh, 0, rules.max_trials);
  const valid = train || (validCount && validSeed && validSize && validRefresh && chosen.length > 0);
  const interval = Number(refresh);
  const search = interval === 0 ? "Fixed layouts" : interval === 1 ? "Every trial" : `Every ${n(interval)} trials`;
  const settings = validSize && validRefresh
    ? `${n(Number(size))} ${Number(size) === 1 ? "layout" : "layouts"}${suite ? " · " + search : ""}` : "Check settings";
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (pending || !valid) return;
    submitting(true); setError("");
    const common = { seed: Number(seed), sample_size: Number(size), budget };
    try {
      await start(train ? { kind: "training" } : suite ?
        { ...common, kind: "suite", trials: Number(trials), block, refresh: Number(refresh) } : { ...common, kind: "practice", day });
    } catch (e) { setError(message(e)); submitting(false); }
  }
  if (busy && live) return <LivePanel live={live} />;
  return <form className="run-form" onSubmit={submit}>
    <div className="form-stack run-options">
      <div className="segment run-type" role="group" aria-label="Test type">
        {options.filter(o => o.available).map(o => <button key={o.id} type="button" aria-pressed={o.id === kind} onClick={() => choose(o.id)}>
          <o.icon />{o.title}</button>)}
      </div>
      <p>{train ? "Start with the initial rates, learn across five days, then replay the same days with a fixed creator. The settings match the assignment run." :
        suite ? "Each trial starts fresh. Compare five learning rounds with a fixed creator on the same selection of layouts." :
          "Build one puzzle from a practice date. Each reader starts in a fresh process. No learned rates will change."}</p>
      {suite && <>
        <IntegerRange label="Five-round trials" sliderLabel="Trial count" unit="trial"
          min={1} max={rules.max_trials} value={trials} onChange={setTrials}
          presets={{ label: "Trial presets", values: [10, 100, 1000, 5000, 10000] }} />
        <label className="field practice-block">Practice dates
          <Select value={block} onChange={e => group(e.target.value)}>
            <option value="all">Alternate available five-day blocks</option>
            {library.blocks.map(b => <option key={b[0]} value={b[0]}>{when(b[0], "tiny")} – {when(b[4])}</option>)}
          </Select>
        </label>
      </>}
      {!train && !suite && <label className="field">Edition
        <Select value={day} onChange={e => pick(e.target.value)}>{days.map(d =>
          <option key={d.date} value={d.date}>{when(d.date, "long")} · {n(d.articles)} articles</option>)}</Select>
      </label>}
      {!train && <fieldset className="field"><legend>Reading budget per topic</legend>
        <div className="segment">
          {(["10", "100", "full"] as const).map(v => <button type="button" aria-pressed={budget === v} key={v} onClick={() => cap(v)}>{v === "full" ? "All articles" : "Up to " + v}</button>)}
        </div>
      </fieldset>}
      {train && chosen.length > 0 && <TrainingDates days={chosen} />}
      {validCount && chosen.length > 0 && <ArticlePlan days={chosen} budget={train ? "full" : budget} />}
      {!train && <Disclosure title="Sampling settings" detail={settings} reveal>
        <div className="sample-settings">
          <IntegerRange label="Layout sample" sliderLabel="Layouts per puzzle" unit="layout"
            min={1} max={library.settings.layout_limit} value={size} onChange={setSize} />
          <label className="field">Seed
            <input type="number" inputMode="numeric" min={0} max={rules.max_seed} required
              aria-invalid={!validSeed} value={seed} onChange={e => setSeed(e.target.value)} />
          </label>
        </div>
        {!validSeed && <p className="wrong">Use a whole number from 0 to {n(rules.max_seed)} for the seed.</p>}
        {suite && <IntegerRange label="Trials per grid search" sliderLabel="Search interval" unit="trial" suffix=" per date block"
          min={0} max={rules.max_trials} value={refresh} onChange={setRefresh}
          presets={{ label: "Search presets", values: [1, 5, 25, 100, 1000] }} />}
        <p className="quiet">Sample up to {n(library.settings.layout_limit)} layouts per puzzle. {suite ?
          (interval === 0 ? "Keep the first set of layouts for each date block." :
            "Each date block gets its own search interval. Both creators use the same fresh grids.") :
          "Change the seed to draw a different sample."}</p>
      </Disclosure>}
    </div>
    <div className="run-confirm">
      {valid && <div className="run-plan" role="status">
        <strong>{n(total)} {total === 1 ? "puzzle" : "puzzles"}{kind !== "practice" && " + " + n(total) + " controls"}</strong>
        <p>{train ? "30 isolated reader plays, including the control." :
          suite ? "Identical control plays are reused. Progress saves after each pair." :
          "3 isolated reader plays."}</p>
      </div>}
      {!valid && <p className="wrong" role="status">{!validCount ? "Check the number of trials." :
        !chosen.length ? "A practice date is required." : "Check the sampling settings."}</p>}
      {error && <Problem>{error}</Problem>}
      <button className="primary main-action" disabled={pending || !valid} type="submit">
        <Play />{pending ? "Starting…" : train ? "Start training" : suite ? "Run benchmark" : "Create puzzle"}
      </button>
    </div>
  </form>;
}

export function Controls({ live, compact = false }: { live: Live; compact?: boolean }) {
  const { control } = useApp();
  const [pending, setPending] = useState(false);
  const [problem, setProblem] = useState("");
  async function act(name: Action) {
    setPending(true); setProblem("");
    try { await control(live.id, name); }
    catch (e) { setProblem(message(e)); }
    finally { setPending(false); }
  }
  const paused = live.status === "paused";
  const stop = live.status === "stopping";
  const pauseLabel = paused ? "Resume" : live.status === "pausing" ? "Pausing…" : "Pause";
  const Icon = paused ? Play : Pause;
  if (!active(live.status)) return null;
  return <div className={compact ? "compact-controls" : "live-controls"}>
    {compact ?
      <IconButton icon={Icon} label={pauseLabel + " run"} onClick={() => act(paused ? "resume" : "pause")} disabled={pending || stop || live.status === "pausing"} /> :
      <button className="secondary" type="button" onClick={() => act(paused ? "resume" : "pause")} disabled={pending || stop || live.status === "pausing"}>
        <Icon />{pauseLabel}</button>}
    {!compact && <button type="button" className="secondary stop" disabled={pending || stop} onClick={() => act("cancel")}>
      <Square />{stop ? "Stopping…" : "Stop and save"}</button>}
    {problem && <Problem>{problem}</Problem>}
  </div>;
}

function progress(live: Live) {
  const training = live.config.kind === "training";
  const done = training ? live.plays : live.done;
  const total = training ? live.total * PEOPLE.length * 2 : live.total;
  return { done: n(done), total: n(total), unit: training ? "reader plays" : "puzzles", ratio: Math.min(1, done / total) };
}
export function LiveBanner() {
  const { live, busy, show, offline } = useApp();
  if (offline) return <div className="offline" role="status"><AlertCircle />Engine disconnected. Restart python run.py, then <button onClick={() => location.reload()}>reload</button>.</div>;
  if (!live || !busy) return null;
  const { ratio, done, total, unit } = progress(live);
  return <div className="live-banner">
    <button type="button" onClick={() => show("live")}>
      <span className="online" />{STATUS[live.status]} <span>{KIND[live.config.kind]}</span>
      <progress value={ratio} max={1} aria-label="Run progress" />
      <b>{done} / {total}</b> <span>{unit} · {n(live.attempts)} attempts</span><ChevronRight />
    </button>
    <Controls compact live={live} />
  </div>;
}

export function LivePanel({ live }: { live: Live }) {
  const { show, runs } = useApp();
  const { ratio, done, total, unit } = progress(live);
  const [err, error] = useState("");
  const { control } = useApp();
  const finished = live.status === "completed";
  const saved = runs.find(r => r.id === live.id);
  const available = finished ? live.total : saved?.done || 0;
  const training = live.config.kind === "training";
  const index = live.phase === "preparing" ? (live.prepared ?? 0) + 1 : null;
  const latest = live.moves?.at(-1);
  async function resume() {
    error("");
    try { await control(live.id, "resume"); }
    catch (e) { error(message(e)); }
  }
  return <div className="form-stack live">
    <div className="between"><h3>{KIND[live.config.kind]}</h3><span className="run-status">{finished && <CircleCheck />}{STATUS[live.status]}</span></div>
    <div><div className="between"><strong>{done} of {total} {unit}</strong>
      <b>{ratio < 1 ? Math.floor(ratio * 100) + "%" : pct(ratio)}</b></div>
      <progress value={ratio} max={1} aria-label="Experiment completion" />
      <div className="between quiet">
        <span>{training ? `${n(live.done)} updates` : `${n(live.plays)} plays`} · {n(live.attempts)} attempts</span><span><Clock3 />{duration(live.elapsed)}</span>
      </div>
    </div>
    {live.error && <Problem>{live.error}</Problem>}
    {active(live.status) && <><Controls live={live} />
      <p className="quiet">{live.status === "paused" ? "This run stays paused when you close the panel." :
        live.status === "stopping" ? "The run will stop and save after the current puzzle." :
        live.status === "pausing" ? "The run will pause after the current puzzle." :
        "You can close this panel. Controls take effect between puzzles."}</p></>}
    {err && <Problem>{err}</Problem>}
    {!active(live.status) && !finished && <button className="secondary" onClick={resume}><Play />Resume saved run</button>}
    {available > 0 && <div className="button-row">
      <button className="primary" onClick={() => { show(null); go("replay", { run: live.id, position: available }); }}>Replay {finished ? "result" : "latest"}<ArrowRight /></button>
      <a className="text-action" href={href("runs", { run: live.id, position: available })} onClick={() => show(null)}>All results<ArrowUpRight /></a>
    </div>}
    {index && active(live.status) && <Loading>Preparing {live.date ? when(live.date) : "editions"} ({index}/{live.config.days.length})</Loading>}
    {!index && <>
      {(live.date || live.scores || latest || live.explanation || live.update) && <div className="subsection">
        <h3>{live.date ? when(live.date) : "Current puzzle"}{live.phase === "control" && " · Control"}</h3>
        {!!live.trial && <p>Trial {n(live.trial)} · Round {live.round} of 5</p>}
        {live.scores && <div className="live-scores">{PEOPLE.map(who =>
          <span key={who}>{PERSON[who].label}<b>{live.scores?.[who] == null ? "Pending" : `${live.scores[who]} / 8`}</b></span>)}</div>}
        {latest && !finished && <p>{PERSON[latest.persona].name} · {latest.word} · {latest.guess || "Blank"} {latest.hit ? <Check /> : <X />}</p>}
        {(live.explanation || live.update) && <p>{live.explanation || live.update?.explanation}</p>}
      </div>}
      {training && !!live.results?.length && <div className="subsection">
        <h3>Learning and control</h3>
        <div className="training-key"><span>Round</span><span>Readers in target</span><span>Scores</span></div>
        {live.results.map(r => {
          const hits = PEOPLE.filter(who => target(r.scores[who])).length;
          return <div className={`live-row training-row ${r.phase}`} key={r.phase + r.round}>
            <span>{r.phase === "training" ? "Round" : "Control"} {r.round}</span>
            <span className="training-hits">
              <span className="run-axis" aria-hidden="true"><i style={{ width: `${100 * hits / PEOPLE.length}%` }} /></span>
              <span>{hits} / {PEOPLE.length}<span className="sr-only"> in target</span></span>
            </span>
            <ScoreTriplet scores={r.scores} labels />
          </div>;
        })}
      </div>}
      {!!live.adaptive?.plays && !!live.control?.plays && <div className="subsection">
        <h3>Average distance from target</h3>
        {[live.adaptive, live.control].map((side, i) => <div key={i} className="live-row distance-row">
          <span>{i ? "Control" : "Learning"}</span>
          <span className="run-axis" aria-hidden="true"><i style={{ width: `${100 * side.mean_distance / 5}%` }} /></span>
          <b title={String(side.mean_distance)}>{side.mean_distance.toFixed(3)} words</b>
        </div>)}
        <p className="quiet">All recorded rounds, including the first shared choice. Lower is better.</p>
        <ScoreBands aggregate={{ adaptive: live.adaptive, control: live.control }} />
      </div>}
    </>}
  </div>;
}
