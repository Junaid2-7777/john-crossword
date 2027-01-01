import {
  ArrowUpRight, BookOpen, CalendarDays, Check, Download, History, RefreshCcw, SlidersHorizontal, TextCursorInput,
} from "lucide-react";
import { useState } from "react";
import { CELL, href, n, pct, PERSON, signed, useApp, when } from "@/lib/local";
import { PEOPLE, type Budget, type Cell, type Person } from "@/lib/model";
import type { Arm, Breakdown, Comparison, Impact, RateStudy, Revision, Studies, TenDays } from "@/lib/studies";
import { Disclosure, External, Fingerprint, ReaderIcon, Select } from "./ui";
import { RateSettings } from "./rate-settings";
import { ClueOrderStudy } from "./order-study";
import { LearningCurve } from "./sequence-study";

type Item = { id: string; label: string; delta: number };
const mean = (x: number) => x.toFixed(3);
const dayLabel = (date: string) => when(date, "tiny");

function Switch<K extends string>({ name, items, selected, onChange }: {
  name: string; items: readonly (readonly [K, string])[]; selected: K; onChange: (v: K) => void;
}) {
  return <div className="segment study-measures" aria-label={name} role="group">
    {items.map(([value, label]) => <button key={value} type="button" aria-pressed={selected === value}
      onClick={() => onChange(value)}>{label}</button>)}
  </div>;
}

function Changes({ title, items, detail = 3, selected, onChange }: {
  title: string; items: Item[]; detail?: number; selected: string; onChange: (id: string) => void;
}) {
  const max = Math.max(1e-6, ...items.map(row => Math.abs(row.delta)));
  return <div className="changes">
    <div className="change-key" aria-hidden="true"><span>Lower</span><span>Higher</span></div>
    <div role="group" aria-label={title}>
      {items.map(({ id, label, delta }) => <button key={id} aria-pressed={selected === id}
        onClick={() => onChange(id)} type="button" className={delta < 0 ? "down" : delta ? "up" : ""}>
        <span>{label}</span>
        <span className="change-track" aria-hidden="true"><i style={{ width: pct(Math.abs(delta) / (2 * max), 4) }} /></span>
        <strong>{signed(delta, detail)}</strong>
      </button>)}
    </div>
  </div>;
}

const comparisons = [
  ["AB", "Continue vs freeze"], ["AC", "Continue vs restart"], ["BD", "Freeze vs fixed"],
] as const;
const arms: Record<Comparison, [Arm, Arm]> = { AB: ["A", "B"], AC: ["A", "C"], BD: ["B", "D"] };

function Continuation({ value }: { value: TenDays }) {
  const [mode, set] = useState<Comparison>("AB");
  const [pick, choose] = useState("");
  const [a, b] = arms[mode];
  const pair = value.contrasts[mode];
  const totals = mode === "BD" ? value.days_6_10 : value.days_7_10;
  const dates = Object.keys(pair.by_date).sort();
  const active = dates.includes(pick) ? pick : dates[0];
  const rows = dates.map(d => ({ id: d, label: dayLabel(d), delta: pair.by_date[d].mean_distance_delta }));
  const detail = value.by_date[active];
  const label = (key: Arm) => value.arms[key];
  return <>
    <h3>What if learning continued?</h3>
    <p>{n(value.trials)} ten-day trials. On day six the creator can keep learning, freeze its five updates,
      restart from scratch or keep the initial rates.</p>
    <Switch name="Ten-day comparison" items={comparisons} selected={mode} onChange={set} />
    <div className="study-delta" aria-live="polite">
      {[a, b].map(s => <div key={s}><small>{label(s)}</small><b>{mean(totals[s].mean_distance)}</b></div>)}
      <div><small>Change</small><b>{signed(pair.mean_distance_delta, 3)}</b></div>
    </div>
    <p className="quiet">Mean words outside 5–6 per reader on days {mode === "BD" ? "6–10" : "7–10"}. Lower is better.
      {" "}{mode === "AB" ? "Both start day six with identical rates." : mode === "AC" ?
        "Only Continue carries the first five days forward." : "Neither updates after day five."}</p>
    <Changes title="Distance change by date" items={rows} selected={active} onChange={choose} />
    <div className="study-detail" aria-live="polite">
      <h4>{dayLabel(active)} · {n(pair.by_date[active].pairs)} pairs</h4>
      <table>
        <thead><tr><th>Strategy</th><th>Distance</th><th>All three</th></tr></thead>
        <tbody>{[a, b].map(s => <tr key={s}><th>{label(s)}</th><td>{mean(detail[s].mean_distance)}</td>
          <td>{pct(detail[s].joint / detail[s].puzzles, 1)}</td></tr>)}</tbody>
      </table>
    </div>
    <p>Across {n(pair.pairs)} pairs, the first strategy came closer {n(pair.closer)} times, tied {n(pair.tie)} times
      and finished farther away {n(pair.worse)} times.</p>
    <Disclosure title="How the comparison works">
      <p>All trials use the ten practice dates and every retained layout. The two strategies see identical options on each day.
        Play starts after all choices are fixed. Each strategy learns only from its own plays.</p>
      <p>{n(value.actual_plays)} reader plays · {n(value.actual_attempts)} attempts · {n(value.unique_puzzles)} distinct puzzles · {n(value.unique_answer_sets)} answer sets.</p>
      <p>All three means that every reader solved five or six on the same puzzle. This experiment is separate from the five required updates.</p>
    </Disclosure>
  </>;
}

function Distribution({ item }: { item: Impact }) {
  const entries = [["control", "Fixed"], ["adaptive", "Learning"]] as const;
  return <table>
    <thead><tr><th>Scores</th><th>0–4</th><th>5–6</th><th>7–8</th></tr></thead>
    <tbody>{entries.map(([side, label]) => {
      const out = item[side];
      return <tr key={side}><th>{label}</th><td>{n(out.below)}</td><td className="inside">{n(out.in_band)}</td><td>{n(out.above)}</td></tr>;
    })}</tbody>
  </table>;
}

function ImpactStudy({ value }: { value: Breakdown }) {
  const [mode, set] = useState<"date" | "reader">("date");
  const [pick, choose] = useState("");
  const rows = mode === "date" ? Object.keys(value.dates).sort().map(id => ({
    id, label: dayLabel(id), data: value.dates[id],
  })) : PEOPLE.map(id => ({ id, label: PERSON[id].label, data: value.readers[id] }));
  const active = rows.find(row => row.id === pick) || rows[0];
  const all = value.overall;
  return <>
    <h3>Where did learning help?</h3>
    <p>Learning minus fixed distance on {n(all.pairs)} pairs with all articles. Lower is closer to five or six solves.
      Each block’s first date had the same choice.</p>
    <Switch name="Break down paired results" items={[["date", "Dates"], ["reader", "Readers"]]}
      selected={mode} onChange={set} />
    <Changes title="Change in distance" items={rows.map(r => ({ ...r, delta: r.data.mean_distance_delta }))}
      selected={active.id} onChange={choose} />
    <div aria-live="polite" className="study-detail">
      <h4>{active.label} · {n(active.data.plays)} scores per strategy</h4>
      <Distribution item={active.data} />
    </div>
    <p>On {n(all.joint_gained)} puzzles, only learning put all three readers in range. On {n(all.joint_lost)}, only the fixed creator did.</p>
    <Disclosure title="How much does one date matter?">
      <p>The overall difference is {signed(all.mean_distance_delta, 3)} words per reader. Leaving out one scored date at a time
        gives {signed(value.without_date_range[0], 3)} to {signed(value.without_date_range[1], 3)}.
        This changes only the averaging. The original learning history stays in place.</p>
    </Disclosure>
  </>;
}

function ScoreStudy({ data }: { data: RateStudy }) {
  const { show } = useApp();
  const [filter, limit] = useState("all");
  const [mask, choose] = useState(31);
  const { cells, first_alternative: example } = data;
  const oneReader = PEOPLE.includes(filter as Person);
  const scope = oneReader ? data.readers[filter as Person] : data.dates[filter] ?? data.overall;
  const { masks, decisions, plays } = scope;
  const fixed = masks[0], active = masks[mask];
  const change = (active.distance - fixed.distance) / plays;
  const effects = cells.map((_, i) => {
    const bit = 1 << i;
    return (masks[mask | bit].distance - masks[mask & ~bit].distance) / plays;
  });
  // Hold the scale fixed while the switches change within this reader or date.
  const range = Math.max(.00001, ...masks.flatMap((row, index) =>
    cells.map((_, i) => Math.abs(row.distance - masks[index ^ (1 << i)].distance) / plays)));
  return <>
    <h3>Which rates changed the scores?</h3>
    <div className="between rate-filter">
      <Select aria-label="Decisions to compare" value={filter} onChange={e => limit(e.target.value)}>
        <option value="all">All readers and dates</option>
        <optgroup label="Reader">{PEOPLE.map(who =>
          <option key={who} value={who}>{PERSON[who].name}</option>)}</optgroup>
        <optgroup label="Practice date">{Object.keys(data.dates).sort().map(date =>
          <option value={date} key={date}>{when(date)}</option>)}</optgroup>
      </Select>
      <span className="quiet">{n(decisions)} decisions</span>
    </div>
    <div className="study-delta" aria-live="polite" aria-atomic>
      <div><small>Fixed</small><b>{(fixed.distance / plays).toFixed(4)}</b></div>
      <div><small>Selected</small><b>{(active.distance / plays).toFixed(4)}</b></div>
      <div className={change < 0 ? "better" : change > 0 ? "worse" : ""}>
        <small>Change</small><b>{signed(change, 4)}</b>
      </div>
    </div>
    <p className="quiet">Mean words outside 5–6 per reader. Lower is better. Every setting uses recorded plays.</p>
    <RateSettings scope={scope} cells={cells} mask={mask} choose={choose} />
    <div className="between score-preset">
      <h4>Use learned rates</h4>
      <div className="segment" role="group" aria-label="Study rate preset">
        <button aria-pressed={mask === 0} onClick={() => choose(0)}>None</button>
        <button aria-pressed={mask === 31} onClick={() => choose(31)}>All</button>
      </div>
    </div>
    <div className="score-switches changes" role="group" aria-label="Learned rates in comparison">
      {cells.map((key, i) => {
        const on = !!(mask & (1 << i)), delta = effects[i];
        return <button type="button" key={key} role="switch" aria-label={CELL[key]} aria-checked={on}
          aria-describedby={`rate-effect-${key}`}
          className={delta < 0 ? "down" : delta ? "up" : ""} onClick={() => choose(mask ^ (1 << i))}>
          <span>{CELL[key]}</span>
          <span className="change-track" aria-hidden="true"><i style={{ width: pct(Math.abs(delta) / (range * 2), 4) }} /></span>
          <strong id={`rate-effect-${key}`}><span className="sr-only">Change in mean distance when on </span>{signed(delta, 4)}</strong>
          <span aria-hidden="true" className="toggle-lamp">{on && <Check />}</span>
        </button>;
      })}
    </div>
    <p className="quiet">Each bar measures the change from off to on with the other four switches as shown.</p>
    <div className="study-detail" aria-live="polite">
      <h4>{oneReader ? "In range" : "All three in range"} on {n(active.joint)} of {n(decisions)} puzzles</h4>
      <table>
        <thead><tr><th>Scores</th><th>0–4</th><th>5–6</th><th>7–8</th></tr></thead>
        <tbody>{[fixed, active].map((row, i) => <tr key={i}>
          <th>{i ? "Selected" : "Fixed"}</th><td>{n(row.below)}</td>
          <td className="inside">{n(row.in_band)}</td><td>{n(row.above)}</td>
        </tr>)}</tbody>
      </table>
      <p>{n(active.changed)} {active.changed === 1 ? "puzzle" : "puzzles"} changed. Distance fell
        on {n(active.closer)} {active.closer === 1 ? "decision" : "decisions"}, held on {n(active.tied)} and rose on {n(active.worse)}.</p>
    </div>
    {example && <a className="text-action" href={href("learning", { run: data.source.run, position: example })}
      onClick={() => show(null)}>Inspect the first choice with three or more puzzles<ArrowUpRight /></a>}
    <Disclosure title="Average across all 120 switch orders">
      <p>Start with the fixed puzzle and turn on the rates one at a time. Average each rate’s change across
        every order. The five numbers add up to the change from none to all before rounding.</p>
      <table>
        <thead><tr><th>Learned rate</th><th>Mean change</th></tr></thead>
        <tbody>{cells.map(key => <tr key={key}><th>{CELL[key]}</th><td>{signed(scope.shares[key] / (120 * plays), 5)}</td></tr>)}</tbody>
      </table>
    </Disclosure>
    <Disclosure title="Where the scores come from">
      <p>All 32 settings use the same options and earlier history from the full-reading run.
        Different choices can change the grid as well as the clues. Only the original learner updates the next day.</p>
      <p>Across the study, {n(data.replayed_plays)} reader sessions repeated the original pairs including round one.
        Other settings added {n(data.added_plays)} plays and {n(data.added_attempts)} attempts.
        Identical choices within a decision share three plays.</p>
    </Disclosure>
  </>;
}

function ForecastStudy({ value }: { value: Breakdown["forecast"] }) {
  const [pick, choose] = useState<Cell>("full_direct");
  const group = value.groups[pick];
  const ids: Cell[] = ["full_direct", "full_indirect", "headline_direct", "headline_partial", "headline_indirect"];
  return <>
    <h3>Which rates changed prediction error?</h3>
    <p>Each bar shows one group’s contribution to a change of <b>{signed(value.brier_delta, 5)}</b> in mean squared error.
      Both forecasts use the same {n(value.matched_attempts)} attempts in rounds 2–5. Lower is better.</p>
    <Changes title="Contributions to prediction error" selected={pick} detail={5}
      items={ids.map(id => ({ id, label: CELL[id], delta: value.groups[id].contribution }))}
      onChange={key => choose(key as Cell)} />
    <div className="study-detail" aria-live="polite">
      <h4>{CELL[pick]} · All five rounds</h4>
      <p>{n(group.hits_all_rounds)} hits on {n(group.attempts_all_rounds)} attempts</p>
      <table>
        <thead><tr><th>Rates</th><th>Prediction error</th></tr></thead>
        <tbody><tr><th>Initial</th><td>{group.initial_brier_all_rounds?.toFixed(5) ?? "No attempts"}</td></tr>
          <tr><th>Updated</th><td>{group.updated_brier_all_rounds?.toFixed(5) ?? "No attempts"}</td></tr></tbody>
      </table>
    </div>
    <Disclosure title="How the numbers add up">
      <p>For each group, sum squared error with updates, subtract squared error at the starting rates, then divide by
        all attempted entries across groups after round one. Skipped clues contribute no observations.</p>
      <p>First-round predictions were identical. Their errors cancel out of the difference. The five contributions add up to the change before rounding.</p>
    </Disclosure>
  </>;
}

function Byline({ date, persona, slot, source }: { date: string; persona: Person; slot: string; source: string }) {
  return <div className="story-byline">
    <span><ReaderIcon who={persona} />{PERSON[persona].label} · {slot}</span>
    <External href={source}>{when(date)} · Source</External>
  </div>;
}

const caps = [["10", "10"], ["100", "100"], ["full", "All"]] as const;
function MoreNews({ value }: { value: Studies["reading"] }) {
  const [who, choose] = useState<"all" | Person>("all");
  const people: readonly Person[] = who === "all" ? PEOPLE : [who];
  const rows = caps.map(([key, label]) => {
    const t = value.totals[key];
    const sum = (field: "solved" | "in_band" | "distance" | "plays") => people.reduce((x, p) => x + t[p][field], 0);
    return { label, solved: sum("solved"), band: sum("in_band"), distance: sum("distance") / sum("plays") };
  });
  const { example, totals } = value;
  const diff = (field: "band" | "solved") => signed(rows[2][field] - rows[0][field], 0);
  const readers = PEOPLE.map(w => [w, PERSON[w].label] as const);
  return <>
    <h3>Does more news help a reader?</h3>
    <p>Hold {n(totals.full.boards.count)} puzzles fixed. Give the same readers up to 10 reports per topic, then 100, then all eligible news.</p>
    <Switch name="Reader in the news study" items={[["all", "All"], ...readers]} selected={who} onChange={choose} />
    <div className="study-detail" aria-live="polite">
      <table>
        <thead><tr><th>Cap</th><th>Solves</th><th>In range</th><th>Distance</th></tr></thead>
        <tbody>{rows.map(row => <tr key={row.label}>
          <th>{row.label}</th><td>{n(row.solved)}</td><td className="inside">{n(row.band)}</td><td>{mean(row.distance)}</td>
        </tr>)}</tbody>
      </table>
      <p>All versus 10 per topic · <b>{diff("solved")}</b> correct entries, <b>{diff("band")}</b> scores in range.</p>
    </div>
    <p className="quiet">Distance is mean words outside 5–6. More evidence can bring a low score up or take a reader past six.</p>
    <h4>A guess that changed</h4>
    <Byline {...example} />
    <blockquote>{example.clue}</blockquote>
    <table>
      <thead><tr><th>Cap</th><th>Letters</th><th>Guess</th><th>Score</th></tr></thead>
      <tbody>{(["10", "full"] as const).map((key, i) => <tr key={key}>
        <th>{key === "10" ? "10" : "All"}</th><td><code>{example.attempts[key]?.pattern ?? "—"}</code></td>
        <td>{example.attempts[key] ? example.attempts[key].guess || "Blank" : "Skipped"}</td><td>{example.scores[i]} / 8</td>
      </tr>)}</tbody>
    </table>
    <p className="quiet">The benchmark also lets the extra reports change the puzzles the creator can build. This comparison changes only the reading list.</p>
  </>;
}

function ClueSwap({ value }: { value: Studies["variants"] }) {
  const { example, totals: { all, boards } } = value;
  const swaps = all.pairs / PEOPLE.length;
  return <>
    <h3>What can one clue change?</h3>
    <p>In {n(swaps)} pairs the grid, answers and seven clues stayed the same. One clue became more direct.</p>
    <Byline {...example} />
    {(["indirect", "direct"] as const).map(key => {
      const arm = example.arms[key];
      const guess = arm.attempts.find(a => a.word === example.slot)?.guess;
      return <div className="swap" key={key}>
        <h4>{key === "direct" ? "Direct" : "Less direct"}</h4>
        <blockquote>{arm.clue}</blockquote>
        <span>Guess <b>{guess === undefined ? "Skipped" : guess || "Blank"}</b> · Score <b>{arm.score} / 8</b></span>
      </div>;
    })}
    <h4>Across {n(all.pairs)} paired reader scores</h4>
    <table>
      <thead><tr><th>Outcome</th><th>Less direct</th><th>Direct</th></tr></thead>
      <tbody>
        <tr><th>Changed clue solved</th><td>{n(all.indirect_hit)}</td><td>{n(all.direct_hit)}</td></tr>
        <tr><th>All correct entries</th><td>{n(all.indirect_solved)}</td><td>{n(all.direct_solved)}</td></tr>
        <tr><th>Scores of 5–6</th><td>{n(all.indirect_in_band)}</td><td>{n(all.direct_in_band)}</td></tr>
        <tr><th>All three in range</th><td>{n(boards.indirect_all_in_band)}</td><td>{n(boards.direct_all_in_band)}</td></tr>
      </tbody>
    </table>
    <p>{n(all.entered_band)} scores entered the target range and {n(all.left_band)} left it. A different guess can change later crossings.</p>
  </>;
}

const versions: Record<Revision, string> = { baseline: "Original", revised: "Wording", registered: "Final method" };
function Versions({ data }: { data: Studies["revisions"] }) {
  const [cap, change] = useState<Budget>("full");
  const all = Object.values(data).flatMap(revision => Object.values(revision));
  const sum = (field: "pairs" | "plays" | "attempts") => all.reduce((v, row) => v + row[field], 0);
  const rows = (Object.keys(versions) as Revision[]).map(id => ({ item: data[id][cap], name: versions[id] }));
  return <>
    <h3>How did the creator change?</h3>
    <div className="study-lead"><b>{n(sum("pairs") / 5)}</b> five-day trials</div>
    <p>Three versions · {n(sum("pairs"))} paired choices · {n(sum("plays"))} reader plays · {n(sum("attempts"))} attempts</p>
    <p className="quiet">All nine schedules use the same ten practice dates. The reader stayed fixed. Only final-method trials are available for individual replay.</p>
    <Switch name="Reading budget per topic" items={[["10", "Up to 10"], ["100", "Up to 100"], ["full", "All articles"]]}
      selected={cap} onChange={change} />
    <div className="study-detail" aria-live="polite">
      <h4>Mean distance outside 5–6 · Lower is better</h4>
      <table>
        <thead><tr><th>Version</th><th>Fixed</th><th>Learning</th></tr></thead>
        <tbody>{rows.map(({ item, name }) => <tr key={name}>
          <th>{name}</th><td>{mean(item.fixed)}</td><td>{mean(item.learning)}</td>
        </tr>)}</tbody>
      </table>
      <h4>All three in range · Higher is better</h4>
      <table>
        <thead><tr><th>Version</th><th>Fixed</th><th>Learning</th></tr></thead>
        <tbody>{rows.map(({ item, name }) => <tr key={name}>
          <th>{name}</th><td>{pct(item.joint_fixed, 2)}</td><td>{pct(item.joint_learning, 2)}</td>
        </tr>)}</tbody>
      </table>
    </div>
    <p>Both tables cover rounds 2–5. Wording revised how clues read. The final method also changed topic access, match scores in clues and grid search on sparse days.</p>
    <Disclosure title="Inputs and distinct decisions">
      <table>
        <thead><tr><th>Version</th><th>Reports</th><th>Puzzles</th><th>Sets</th></tr></thead>
        <tbody>{rows.map(({ item, name }) => <tr key={name}>
          <th>{name}</th><td>{n(item.articles)}</td><td>{n(item.puzzles)}</td><td>{n(item.sets)}</td>
        </tr>)}</tbody>
      </table>
      <p>Counts include round one. Sets count the different groups of eight answers without their wording or positions.</p>
    </Disclosure>
  </>;
}

const topics = [
  ["ten", "Ten days", RefreshCcw], ["days", "By date", CalendarDays], ["rates", "Five rates", SlidersHorizontal],
  ["news", "More news", BookOpen], ["clues", "Clue swap", TextCursorInput], ["revisions", "Revisions", History],
] as const;
const commands = {
  ten: "ten_day_study", days: "learning_breakdown", rates: "learning_breakdown",
  news: "reading_study --require-all", clues: "variant_study --all-development", revisions: "scale_report registered",
};
export function StudyExplorer({ value }: { value: Studies }) {
  const [key, select] = useState<(typeof topics)[number][0]>("ten");
  const [measure, setMeasure] = useState<"score" | "forecast">("score");
  const [clue, setClue] = useState<"swap" | "order">("swap");
  const [dateView, setDateView] = useState<"paired" | "curve">("paired");
  const scores = key === "rates" && measure === "score" && value.rates;
  const orders = key === "clues" && clue === "order" && value.orders;
  const sequence = key === "days" && dateView === "curve" && value.sequence;
  const command = sequence ? "sequence_study" : orders ? "order_study" : scores ? "rate_study" : commands[key];
  function content() {
    switch (key) {
      case "ten": return <Continuation value={value.ten} />;
      case "days": return sequence ? <LearningCurve data={sequence} /> : <ImpactStudy value={value.breakdown} />;
      case "rates": return scores ? <ScoreStudy data={scores} /> : <ForecastStudy value={value.breakdown.forecast} />;
      case "clues": return orders ? <ClueOrderStudy data={orders} /> : <ClueSwap value={value.variants} />;
      case "news": return <MoreNews value={value.reading} />;
      case "revisions": return <Versions data={value.revisions} />;
    }
  }
  return <>
    <div className="study-menu" role="group" aria-label="Practice study">
      {topics.map(([id, label, Icon]) => <button type="button" key={id} aria-pressed={key === id}
        onClick={() => select(id)}><Icon />{id === "clues" && value.orders ? "Clues" : label}</button>)}
    </div>
    <section className="study-block explore-study" key={key}>
      {key === "days" && value.sequence && <Switch name="Practice date comparison" selected={dateView}
        onChange={setDateView} items={[["paired", "Paired scores"], ["curve", "Learning curve"]]} />}
      {key === "rates" && value.rates && <Switch name="Rate comparison" selected={measure}
        onChange={setMeasure} items={[["score", "Reader scores"], ["forecast", "Prediction error"]]} />}
      {key === "clues" && value.orders && <Switch name="Clue comparison" selected={clue}
        onChange={setClue} items={[["swap", "Clue swap"], ["order", "Clue order"]]} />}
      {content()}
      <Disclosure title="Check this study">
        <p>The studies use the same ten practice dates, 11–20 December. They are separate from the required five updates and the three final puzzles.</p>
        {orders && <p>{n(orders.trials)} full-reading trials used {n(orders.distinct_boards)} distinct dated boards in rounds 2–5.
          Repeated boards retain their original weight. Only the order changes. Each ordering of untried clues after a stop counts separately.
          These calculations add no training data and cannot predict human play.</p>}
        {sequence && <>
          <p>Each of the {n(sequence.schedules)} schedules holds one date out of training. The scoring date never updates the creator.
            All schedules use the same puzzle options for each date. Reordering the dates creates no new evidence about future news.</p>
          <p>The {n(sequence.scored_positions)} scored positions use {n(sequence.prefix_positions)} distinct training histories paired with a scoring date.
            Reusing identical puzzles left {n(sequence.distinct_boards)} distinct boards, {n(sequence.actual_plays)} reader plays
            and {n(sequence.actual_attempts)} attempts.</p>
        </>}
        <p>From the repository root, run</p>
        <code>python -B -m tools.{command} --check</code>
        {orders && <Fingerprint label="Clue order study" text={orders.digest} />}
        <Fingerprint label="Study index" text={value.digest} />
        <a href="/api/results/studies.json" className="text-action" download><Download />Study tables · JSON</a>
      </Disclosure>
    </section>
  </>;
}
