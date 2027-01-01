import { useState } from "react";
import { n, pct, PERSON, signed, when } from "@/lib/local";
import { PEOPLE, type Person } from "@/lib/model";
import type { SequenceRow, SequenceStudy } from "@/lib/studies";
import { Slider } from "./range";
import { Disclosure, Select } from "./ui";

// Each checkpoint scores the same schedules. Difference the totals before rounding.
const delta = (row: SequenceRow, before: SequenceRow) =>
  (row.distance_sum - before.distance_sum) / row.reader_cases;
const change = (v: number) => signed(v, v && Math.abs(v) < .00001 ? 7 : 5);
const direction = (v: number) => v < 0 ? "better" : v > 0 ? "worse" : undefined;
const updates = (k: number) => `${k} ${k === 1 ? "update" : "updates"}`;

function Curve({ rows, step, choose }: { rows: SequenceRow[]; step: number; choose: (v: number) => void }) {
  const peak = Math.max(...rows.map(row => row.distance));
  const interval = [.025, .05, .1, .2, .25, .5, 1, 2].find(size => peak <= 4 * size)!;
  const ticks = Math.max(2, Math.ceil(peak / interval));
  const ceiling = ticks * interval;
  const x = (i: number) => pct((i + .5) / rows.length, 5);
  const describe = (row: SequenceRow) => `${updates(row.updates)}, ${row.distance.toFixed(5)} words outside 5–6`;
  return <div className="sequence-curve">
    <div className="between"><h4>Distance from 5–6</h4><small>Words per reader · Lower is better</small></div>
    <div className="sequence-plot">
      <div role="img" aria-label={rows.map(describe).join(". ")}>
        {Array.from({ length: ticks + 1 }, (_, i) => <span className="sequence-guide" key={i}
          style={{ bottom: pct(i / ticks, 5) }}>{Number((i * interval).toFixed(3))}</span>)}
        <i className="sequence-cursor" style={{ left: x(step) }} />
        <svg aria-hidden viewBox="0 0 5 100" preserveAspectRatio="none">
          <polyline fill="none" vectorEffect="non-scaling-stroke" points={rows.map(row =>
            `${row.updates},${100 * (1 - row.distance / ceiling)}`).join(" ")} />
        </svg>
        {rows.map(row => <span key={row.updates} className="sequence-point"
          data-selected={row.updates === step || undefined}
          style={{ left: x(row.updates), bottom: pct(row.distance / ceiling, 5) }}>
          <b>{row.distance.toFixed(4)}</b>
        </span>)}
      </div>
      <div className="sequence-scale" aria-hidden="true">
        {rows.map(row => <span key={row.updates} data-selected={row.updates === step || undefined}>{row.updates}</span>)}
      </div>
      <Slider label="Number of training updates" min={0} max={5} value={step} onChange={choose}
        valueText={describe(rows[step])} />
    </div>
  </div>;
}

function Checkpoint({ row, previous, individual }: { row: SequenceRow; previous?: SequenceRow; individual: boolean }) {
  const diff = previous && delta(row, previous);
  return <div className="sequence-step" aria-live="polite" aria-atomic>
    <div className="between">
      <h4>{updates(row.updates)} · {row.distance.toFixed(5)} words</h4>
      {diff !== undefined && previous ? <strong className={direction(diff)}>
        {change(diff)} vs {updates(previous.updates)}
      </strong> : <strong>Fixed creator</strong>}
    </div>
    {previous ? <>
      <div className="pair-bar" aria-hidden="true">
        <span style={{ flex: row.closer }} /><span style={{ flex: row.tied }} /><span style={{ flex: row.worse }} />
      </div>
      <div className="pair-key">
        <span>{n(row.closer)} closer</span><span>{n(row.tied)} tied</span><span>{n(row.worse)} farther</span>
      </div>
      <p>The puzzle changed in {n(row.changed)} of {n(row.schedules)} schedules.</p>
    </> : <p>The creator used its starting rates. This is the baseline for all five updates.</p>}
    <p>{individual ? "This reader" : "All three readers"} reached 5–6 in <b>{n(row.joint)} schedules</b>
      {" "}({pct(row.joint / row.schedules, 2)}).</p>
  </div>;
}

function TrainingOrder({ effect }: { effect: SequenceStudy["order_effect"] }) {
  const entries = [
    ["Puzzle choice", effect.choice_changed],
    ["Reader scores", effect.scores_changed],
    ["All three in range", effect.joint_changed],
  ] as const;
  return <section className="sequence-order">
    <div className="between"><h4>What changed with training order?</h4><small>All dates and readers</small></div>
    <p>Each of the {n(effect.groups)} groups keeps the same scoring date and five training dates.
      The bars count groups where the outcome varied across the {n(effect.orders_per_group)} training orders.</p>
    {entries.map(([name, count]) => <div className="sequence-order-row" key={name}>
      <span>{name}</span>
      <div aria-hidden="true"><i style={{ width: pct(count / effect.groups, 5) }} /></div>
      <b>{n(count)}</b><span>{pct(count / effect.groups, 1)}</span>
    </div>)}
    <p className="quiet">After five updates, the gap between the highest and lowest mean distances
      averaged <b>{effect.mean_range.toFixed(5)}</b> words per reader. The largest gap was <b>{effect.max_range.toFixed(5)}</b>.</p>
  </section>;
}

export function LearningCurve({ data }: { data: SequenceStudy }) {
  const [filter, set] = useState("all");
  const [step, choose] = useState(5);
  const individual = PEOPLE.includes(filter as Person);
  const rows = individual ? data.readers[filter as Person] : data.dates[filter] ?? data.overall;
  const diff = delta(rows[5], rows[0]);
  return <div className="sequence-study">
    <h3>How do scores change after each update?</h3>
    <p>Each schedule scores one fixed practice date after 0–5 updates on other dates in any order.
      Formal testing stays chronological.</p>
    <div className="between">
      <Select aria-label="Learning curve for" value={filter} onChange={event => set(event.target.value)}>
        <option value="all">All readers and dates</option>
        <optgroup label="Reader">{PEOPLE.map(who =>
          <option key={who} value={who}>{PERSON[who].name}</option>)}</optgroup>
        <optgroup label="Scoring date">{Object.keys(data.dates).sort().map(day =>
          <option key={day} value={day}>{when(day)}</option>)}</optgroup>
      </Select>
      <span className="quiet">{n(rows[0].schedules)} schedules</span>
    </div>
    <div className="study-delta">
      <div><small>0 updates · Fixed</small><b>{rows[0].distance.toFixed(5)}</b></div>
      <div><small>5 updates</small><b>{rows[5].distance.toFixed(5)}</b></div>
      <div className={direction(diff)}><small>Change in words</small><b>{change(diff)}</b></div>
    </div>
    <Curve rows={rows} step={step} choose={choose} />
    <Checkpoint row={rows[step]} previous={rows[step - 1]} individual={individual} />
    <Disclosure title="Scores and untried entries">
      <table>
        <thead><tr><th>Updates</th><th>0–4</th><th>5–6</th><th>7–8</th><th>Untried</th></tr></thead>
        <tbody>{rows.map(row => <tr key={row.updates} aria-current={step === row.updates ? "step" : undefined}>
          <th scope="row">{row.updates}</th><td>{n(row.below)}</td><td className="inside">{n(row.in_band)}</td>
          <td>{n(row.above)}</td><td>{n(row.skipped)}</td>
        </tr>)}</tbody>
      </table>
      <p className="quiet">Each row groups {n(rows[0].reader_cases)} scores by words solved.
        Untried counts the clues left after stopping.</p>
    </Disclosure>
    <TrainingOrder effect={data.order_effect} />
  </div>;
}
