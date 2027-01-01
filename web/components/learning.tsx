import {
  ArrowRight, ArrowUpRight, ChartNoAxesCombined, Check, Download, Equal, Info,
  ListChecks, MousePointerClick, X,
} from "lucide-react";
import { useState } from "react";
import type { Page, Pairs, Policy, Replay, Row, RunDetail, Side, Summary } from "@/lib/model";
import { CELLS, PEOPLE } from "@/lib/model";
import { CELL, go, href, n, pct, PERSON, signed, useApp, useData, when } from "@/lib/local";
import { PuzzleTitle } from "./puzzle";
import { ExploreRates } from "./decision";
import { ScoreForecast } from "./forecast";
import { Inputs } from "./runs";
import { Disclosure, Fingerprint, OpenLink, ReaderIcon, Remote } from "./ui";

function Timeline({ rounds, run, trace }: { rounds: Row[]; run: RunDetail; trace: Replay }) {
  const [scores, show] = useState(!trace.control);
  const { mark } = useApp();
  const avg = run.kind === "suite" && !scores && run.summary?.rounds?.length
    ? run.summary.rounds.filter(group => group.pairs > 0) : undefined;
  const lines = scores ? PEOPLE.map(who => ({
    color: `var(--${who})`, label: PERSON[who].label, values: rounds.map(row => row.scores[who]),
  })) : [
    { label: run.kind === "audit" ? "After training" : "Learning", color: "var(--blue)", values: avg ? avg.map(r => r.adaptive.mean_distance) : rounds.map(r => r.distance) },
    { label: "Control", color: "var(--gray)", values: avg ? avg.map(r => r.control.mean_distance) : rounds.map(r => r.distance - (r.delta || 0)) },
  ];
  const length = lines[0].values.length;
  if (length < 2) return null;
  const maximum = scores ? 8 : Math.max(1, Math.ceil(Math.max(...lines.flatMap(line => line.values))));
  const x = (i: number) => 46 + i * (538 / (length - 1));
  const y = (value: number) => 204 - value * 180 / maximum;
  const grid = scores ? [8, 6, 5, 4, 2, 0] : Array.from({ length: 5 }, (_, i) => maximum * (1 - i / 4));
  return <section className="timeline panel-section">
    <div className="between">
      <h2>{scores ? "Reader scores" : "Distance from 5–6"}</h2>
      {trace.control && <div className="segment" role="group" aria-label="Chart metric">
        <button onClick={() => show(false)} aria-pressed={!scores}>Distance</button>
        <button onClick={() => show(true)} aria-pressed={scores}>Scores</button>
      </div>}
    </div>
    <p className="quiet">{scores ?
      (run.kind === "suite" ? `Trial ${n(trace.header.trial)}. ` : "") + "The shaded band marks the target." :
      (avg ? "Averages across recorded trials. " : "Average across three readers. ") + "Closer to zero is better."}</p>
    <div className="legend">{lines.map(l => <span key={l.label}><i style={{ background: l.color }} />{l.label}</span>)}</div>
    <svg className="learning-plot" role="img" viewBox="0 0 630 224"
      aria-label={lines.map(l => l.label + " by round, " + l.values.map(v => +v.toFixed(2)).join(", ")).join(". ")}>
      {scores && <rect x="31" y={y(6.28)} width="566" height={y(4.72) - y(6.28)} rx="5" className="aim" />}
      {grid.map(k => <g key={k}>
        <text x="24" y={y(k)} textAnchor="end" dominantBaseline="central">{Number(k.toFixed(2))}</text>
        <line x1="36" y1={y(k)} x2="595" y2={y(k)} className="guide" />
      </g>)}
      <line x1={x(trace.round - 1)} x2={x(trace.round - 1)} y1="10" y2="216" className="marker" />
      {lines.map((l, li) => <g key={l.label}>
        <polyline points={l.values.map((v, i) => `${x(i)},${y(v)}`).join(" ")}
          stroke={l.color} fill="none" strokeDasharray={!scores && li ? "7 6" : undefined} strokeWidth={3.3} strokeLinejoin="round" />
        {l.values.map((v, i) => <circle cx={x(i)} cy={y(v)} r={8 - li * 1.6}
          fill={l.color} stroke="var(--paper)" strokeWidth={1.5} key={i}>
          <title>{l.label} · Round {i+1} · {+v.toFixed(3)}</title>
        </circle>)}
      </g>)}
    </svg>
    <div className="plot-axis">{lines[0].values.map((_, i) => {
      const row = rounds[i];
      const byRound = avg && (run.config.blocks?.length ?? 0) > 1;
      return <button key={i} disabled={!row} aria-pressed={row?.position === mark.position}
        onClick={() => row && go("learning", { run: run.id, position: row.position })}>
        {byRound || !row ? "R" + (i + 1) : when(row.date, "tiny")}</button>;
    })}</div>
    <Disclosure title="Read exact values">
      <table><thead><tr><th>Date</th>{lines.map(l => <th key={l.label}>{l.label}</th>)}</tr></thead>
        <tbody>{lines[0].values.map((_, i) => <tr key={i}><th>{avg ? "Round " + (i + 1) : when(rounds[i].date, "tiny")}</th>
          {lines.map(l => <td key={l.label}>{scores ? l.values[i] : l.values[i].toFixed(3)}</td>)}</tr>)}</tbody>
      </table>
    </Disclosure>
  </section>;
}

function Paired({ matched: m, audit }: { matched: Pairs; audit: boolean }) {
  const a = m.adaptive, c = m.control;
  const diff = m.mean_distance_delta;
  return <section className="compare panel-section">
    <h2>Did learning help?</h2>
    <p className="quiet">{audit
      ? "Both follow-up dates. Each creator chose with fixed rates before either saw the results."
      : "Rounds 2–5 only. Both creators started with the same puzzle."}</p>
    <div className="effect">
      <b className={diff < 0 ? "better" : diff > 0 ? "worse" : ""}>{signed(diff, 3)}</b>
      <span>words from target<br />relative to control</span>
    </div>
    <p>The {audit ? "trained" : "learning"} creator averaged <b>{a.mean_distance.toFixed(3)}</b> words outside the target. The control averaged <b>{c.mean_distance.toFixed(3)}</b>.</p>
    <div className="pair-bar" aria-hidden="true">
      <span style={{ flex: m.improved }} /><span style={{ flex: m.tied }} /><span style={{ flex: m.regressed }} />
    </div>
    <div className="pair-key"><span>{n(m.improved)} better</span><span>{n(m.tied)} tied</span><span>{n(m.regressed)} worse</span></div>
    <p className="quiet">The choice changed in {n(m.changed)} of {n(m.pairs)} comparisons.</p>
    <Disclosure title="More outcomes">
      <table><thead><tr><th>Outcome</th><th>{audit ? "Trained" : "Learning"}</th><th>Control</th></tr></thead><tbody>
        <tr><th>In target</th><td>{pct(a.in_band_rate, 1)}</td><td>{pct(c.in_band_rate, 1)}</td></tr>
        <tr><th>All three in target</th><td>{n(a.all_in_band)}</td><td>{n(c.all_in_band)}</td></tr>
        <tr><th>Reached miss limit</th><td>{n(a.gave_up)}</td><td>{n(c.gave_up)}</td></tr>
        {a.early_stops != null && <>
          <tr><th>Ended before clue 8</th><td>{n(a.early_stops)}</td><td>{n(c.early_stops)}</td></tr>
          <tr><th>Entries left untried</th><td>{n(a.skipped)}</td><td>{n(c.skipped)}</td></tr>
        </>}
        <tr><th>Worst distance</th><td>{a.worst_distance}</td><td>{c.worst_distance}</td></tr>
        <tr><th>Prediction error</th><td>{a.brier.toFixed(4)}</td><td>{c.brier.toFixed(4)}</td></tr>
      </tbody></table>
      <p className="quiet">On the same {n(a.attempts)} attempted entries, initial rates would have had a mean squared error of {a.frozen_brier?.toFixed(4)}. The control column describes the control’s own boards.</p>
    </Disclosure>
  </section>;
}

function Dist({ side }: { side: Side }) {
  const peak = Math.max(1, ...side.solved_histogram);
  return <div className="score-dist" aria-label="Solved entries per play">
    {side.solved_histogram.map((v, i) => <div key={i} className={i === 5 || i === 6 ? "within" : ""}
      title={`${n(v)} plays solved ${i} entries`}>
      <strong>{n(v)}</strong><span style={{ height: pct(v / peak, 2) }} /><small>{i}</small>
    </div>)}
  </div>;
}
function Breadth({ summary }: { summary: Summary }) {
  const cal = summary.calibration?.adaptive;
  return <section className="breadth panel-section">
    <h2>What the trials covered</h2>
    <p>{n(summary.pairs!)} pairs across {summary.dates!.length} news dates produced <b>{n(summary.unique_puzzles!.combined)} distinct puzzles</b> across both creators.
      {" "}{n(summary.actual_plays!)} reader plays ran and {n(summary.reused_plays!)} identical control plays were reused.</p>
    <p className="quiet">Each trial starts from the same rates. Repetition tests different layout samples on these dates. It cannot establish performance on fresh news.</p>
    {summary.construction && <Disclosure title="Grid searches and variety">
      <p>Across {n(summary.construction.pools)} daily searches, the creator kept {n(summary.construction.layouts)} layouts with {n(summary.construction.combinations)} eligible clue combinations. Totals include repeats across searches.</p>
      {!!summary.construction.reused_pools && <p>In {n(summary.construction.reused_pools)} searches, no new valid layouts were available. Both creators used the original pool for that date.</p>}
      <p>Both creators together chose {n(summary.unique_answer_sets!)} distinct sets of eight answers. Changing only the grid or a clue counts as a different puzzle with the same answer set.</p>
      {summary.exposure && <p>Learning draws on {n(summary.exposure.adaptive.unique_answers)} distinct answers from {n(summary.exposure.adaptive.unique_articles)} articles.</p>}
    </Disclosure>}
    <div className="two-col">
      <div><h3>Learning · all rounds</h3><Dist side={summary.adaptive!} /></div>
      <div><h3>Control · all rounds</h3><Dist side={summary.control!} /></div>
    </div>
    <p className="quiet">Number of plays by solved entries, from 0 to 8.</p>
    {cal && <Disclosure title="Calibration of attempted entries">
      <p>Of {n(cal.attempts)} attempts, these groups compare average predicted chance with observed hits. The average absolute gap weighted by group size was {pct(cal.expected_calibration_error, 1)}.</p>
      <table><thead><tr><th>Range</th><th>Attempts</th><th>Predicted</th><th>Observed</th></tr></thead>
        <tbody>{cal.bins.filter(b => b.attempts).map(b => <tr key={b.lower}>
          <th>{pct(b.lower)}–{pct(b.upper)}</th><td>{n(b.attempts)}</td><td>{pct(b.mean_probability!, 1)}</td><td>{pct(b.hit_rate!, 1)}</td>
        </tr>)}</tbody></table>
    </Disclosure>}
    {!!summary.blocks?.length && <Disclosure title="Results by group of dates">
      {summary.blocks.map(b => <p key={b.dates[0]}>{b.dates.length > 1 && when(b.dates[0], "tiny") + " – "}{when(b.dates[b.dates.length - 1])} · {n(b.pairs)} {b.pairs === 1 ? "pair" : "pairs"}.
        {b.matched.pairs > 0 && ` Rounds 2–5 changed average distance by ${signed(b.matched.mean_distance_delta, 3)}.`}</p>)}
    </Disclosure>}
  </section>;
}

function Rates({ data }: { data: Replay }) {
  const { update, state_after, state_before } = data;
  const groups = CELLS.filter(key => state_after.counts[key]);
  const rate = (counts: Policy["counts"][keyof Policy["counts"]]) => counts[0] / (counts[1] + counts[0]);
  return <div className="rates">
    <div className="between"><h3>{update ? "What changed" : state_after.round ? "Rates after five updates" : "Initial rates"}</h3>
      <span className="quiet">Round {state_after.round}</span>
    </div>
    {update && <p>{update.explanation}</p>}
    {groups.map(cell => {
      const a = rate(state_before.counts[cell]), b = rate(state_after.counts[cell]);
      const counts = state_after.counts[cell];
      const delta = update?.delta[cell];
      return <div className="rate" key={cell}>
        <div><strong>{CELL[cell]}</strong><span>{delta ? `${delta[0]} hits · ${delta[1]} misses` : `${counts[0]} / ${counts[0]+counts[1]} including prior`}</span></div>
        <div className="rate-track" aria-hidden="true">
          <span style={{ width: pct(b, 3) }} />{update && <i style={{ left: pct(a, 3) }} />}
        </div>
        <div className="rate-read">{update && <>{pct(a, 1)}<ArrowRight /></>}<b>{pct(b, 1)}</b></div>
      </div>;
    })}
    <Disclosure title="How the rates work">
      <p>The editor counts the clue’s informative words that also appear in the headline. A reader with the full story gets a direct or indirect clue. A direct clue quotes the headline with a blank or shares at least two terms and 40% of its words.</p>
      {groups.includes("headline_partial") && <p>For readers with just the headline, a blank in the title or at least two shared terms covering half the clue gives strong support. Of the rest, those with at least 20% shared terms are partial. The others have low support.</p>}
      <p>Each rate is hits divided by attempts, starting with a small prior count. Each confirmed answer adds a hit. A wrong answer or blank adds a miss. Stopping leaves later entries uncounted.</p>
      <table><thead><tr><th>Including prior</th><th>Hits</th><th>Misses</th></tr></thead>
        <tbody>{groups.map(key => <tr key={key}><th>{CELL[key]}</th>
          {state_after.counts[key].map((v, i) => <td key={i}>{v}</td>)}</tr>)}</tbody>
      </table>
    </Disclosure>
  </div>;
}

function Prediction({ trace }: { trace: Replay }) {
  const { boot } = useApp();
  const { choice, metrics } = trace;
  const [who, select] = useState(PEOPLE[0] as typeof PEOPLE[number]);
  const forecast = choice.forecast[who];
  return <div className="forecast">
    <h3>Prediction and play</h3>
    <div className="forecast-buttons">{PEOPLE.map(id => <button key={id} className={id} title={PERSON[id].label} aria-pressed={id === who} onClick={() => select(id)}>
      <ReaderIcon who={id} /><span>{PERSON[id].label}</span></button>)}</div>
    <dl className="facts">
      <div><dt>Expected solves</dt><dd>{forecast.expected_solved.toFixed(2)}</dd></div>
      <div><dt>Actual solves</dt><dd>{metrics.solved[who]}</dd></div>
      <div><dt>Chance of 5–6</dt><dd>{pct(forecast.in_band_probability, 1)}</dd></div>
      <div><dt>Chance of stopping</dt><dd>{pct(forecast.stop_probability, 1)}</dd></div>
    </dl>
    <ScoreForecast key={who} current={forecast} initial={choice.frozen_forecast[who]}
      actual={metrics.solved[who]} limit={boot.rules.limits[who]} />
    <Disclosure title="Estimated hits and observed outcomes">
      <p>Sorted in forecast order. The reader independently chose what to attempt and when.</p>
      <table><thead><tr><th>Entry</th><th>Chance</th><th>Step</th><th>Result</th></tr></thead>
        <tbody>{forecast.order.map(id => {
          const seq = trace.audits[who].attempts;
          const at = seq.findIndex(a => a.word === id);
          return <tr key={id}><th>{id} · {choice.words.find(w => w.id === id)?.answer}</th>
            <td>{pct(forecast.word_probs[id], 1)}</td><td>{at === -1 ? "—" : at + 1}</td>
            <td>{at === -1 ? "Skipped" : seq[at].hit ? <Check className="right" aria-label="Hit" /> : <X className="wrong" aria-label="Miss" />}</td></tr>;
        })}</tbody>
      </table>
    </Disclosure>
  </div>;
}

function LearningBody({ trace, run, rounds }: { trace: Replay; run: RunDetail; rounds: Row[] }) {
  const { mark } = useApp();
  const { choice, header: row, comparison } = trace;
  const selection = choice.selection;
  const summary = run.summary;
  const manifest = trace.search_manifest || run.manifests?.[trace.date];
  const comparisonReady = summary?.matched && summary.matched.pairs > 0;
  return <>
    <PuzzleTitle title="Learning" date={trace.date} />
    <div className="learning-body">
      {summary?.unique_puzzles && <div className="context-note"><Info />Run-wide comparisons include every saved trial. The selected puzzle is trial {n(row.trial)}, round {row.round}.</div>}
      <div className={rounds.length > 1 ? "insights" : ""}>
        <Timeline trace={trace} run={run} rounds={rounds} />
        {comparisonReady ? <Paired matched={summary!.matched!} audit={run.kind === "audit"} /> :
        <section className="panel-section overview">
          <h2>{run.kind === "finals" ? "Frozen evaluation" : "One puzzle"}</h2>
          <p>{summary?.explanation || "The creator used its initial rates for this puzzle. Training updates the rates after each day."}</p>
          <p>{row.in_band} of 3 readers reached the target on {when(trace.date)}. Mean distance was {row.distance.toFixed(2)} words.</p>
          <OpenLink href={href("replay", mark)}>Inspect the plays</OpenLink>
        </section>}
      </div>
      {summary?.unique_puzzles && <Breadth summary={summary} />}
      <section className="panel-section checkpoint">
        <div className="between">
          <h2><ChartNoAxesCombined />{trace.update ? `Round ${trace.round}` : "Puzzle"} · {when(trace.date)}</h2>
          <OpenLink href={href("replay", mark)}>Replay</OpenLink>
        </div>
        {comparison && <div className="compare-note">
          {comparison.changed ? <MousePointerClick /> : <Equal />}
          <span>{comparison.changed ?
            (comparison.layout_changed ? "Learning changed the selected grid." : "Learning changed the wording on the same grid.") :
            "Both creators selected the same puzzle."}{" "}
            {comparison.answers_added.length > 0 && `The new answers were ${comparison.answers_added.join(", ")}. `}
            {comparison.clues_changed.length > 0 && `New clues for ${comparison.clues_changed.join(", ")}. `}
            Mean distance changed by {signed(comparison.mean_distance_delta, 3)} words.
          </span>
        </div>}
        <div className="two-col"><Rates data={trace} /><Prediction trace={trace} /></div>
      </section>
      <section className="panel-section selection">
        <div className="between decision-entry">
          <h2><ListChecks />Why this puzzle?</h2><ExploreRates trace={trace} />
        </div>
        <p>The creator considered <b>{n(selection.layout_count)} layouts</b> and <b>{n(selection.combination_count)} clue combinations</b>. It compared {n(selection.signature_count)} different difficulty profiles before the first guess.</p>
        <ol className="choice-lines">
          <li><span>Selected puzzle</span><b>{choice.loss.toFixed(4)} forecast loss</b></li>
          {selection.runner_up && <li><span>Next best profile</span><b>{selection.runner_up.loss.toFixed(4)} forecast loss</b></li>}
        </ol>
        <p className="quiet">The forecast accounts for early stops. Loss is expected distance from 5–6, averaged across the readers, plus half the highest reader distance. Lower wins. The editor breaks ties using clue variety, balance and quality.</p>
        {manifest && <Disclosure title="Search inputs and reproducibility">
          <Inputs item={manifest} run={run.id} />
          <div className="live-row">Selection seed<b>{selection.seed}</b></div>
          <Fingerprint label="Layout sample" text={choice.sample_digest} />
          <Fingerprint label="Puzzle" text={choice.id} />
          <Fingerprint label="Record" text={row.digest} />
        </Disclosure>}
      </section>
      <div className="button-row">
        {run.kind === "training" && run.status === "completed" &&
          <a className="secondary" href={`/api/runs/${run.id}/improvement.md`} download><Download />Improvement log</a>}
        <a className="text-action" href={href("runs", mark)}>Results and downloads<ArrowUpRight /></a>
      </div>
    </div>
  </>;
}
export function Learning() {
  const { mark, run } = useApp();
  const prefix = `/api/runs/${mark.run}`;
  const detail = useData<RunDetail>(prefix, run?.updated);
  const trace = useData<Replay>(prefix + `/rounds/${mark.position}`);
  const offset = Math.floor((mark.position - 1) / 5) * 5;
  const rounds = useData<Page<Row>>(prefix + `/rounds?offset=${offset}&limit=5`, run?.done);
  return <Remote value={detail}>{r =>
    <Remote value={trace}>{t =>
      <Remote value={rounds}>{items =>
        <LearningBody trace={t} run={r} rounds={items.items} />}
      </Remote>}
    </Remote>}
  </Remote>;
}
