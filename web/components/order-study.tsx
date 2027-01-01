import { useState } from "react";
import { n, pct, PERSON, target, when } from "@/lib/local";
import { PEOPLE, type Person } from "@/lib/model";
import type { OrderScope, OrderStudy } from "@/lib/studies";
import { Slider } from "./range";
import { Disclosure, Select } from "./ui";

type Side = OrderScope["fixed"];
const creators = [["fixed", "Fixed"], ["learning", "Learning"]] as const;
const weights = [["actual", "Recorded"], ["uniform", "Uniform"]] as const;
const distance = (x: number) => x && Math.abs(x) < .00001 ? x.toPrecision(3) : x.toFixed(5);
const rate = (x: number) => x > 0 && x < .00001 ? "<0.001%" : x < 1 && x > .99999 ? ">99.999%" : pct(x, 3);
const expected = (x: number) => x > 0 && x < .1 ? "<0.1" :
  x.toLocaleString("en-US", { minimumFractionDigits: 1, maximumFractionDigits: 1 });

function finding(scope: OrderScope) {
  const closer = (d: number) => d < 0 ? "Learning came closer to 5–6" :
    d > 0 ? "The fixed creator came closer to 5–6" : "The creators tied";
  const recorded = closer(scope.actual_delta), uniform = closer(scope.uniform_delta);
  return recorded === uniform ? `${recorded} in recorded play and on average over all orders.` :
    `${recorded} in recorded play. ${uniform} on average over all orders.`;
}

function Scores({ scope, orders }: { scope: OrderScope; orders: number }) {
  const [mode, select] = useState<"actual" | "uniform">("uniform");
  const [score, choose] = useState(5);
  const uniform = mode === "uniform";
  const count = (side: Side, i: number) => uniform ? side.score_histogram[i] / orders : side.actual_histogram[i];
  // The same vertical scale applies to played counts and expected counts.
  const peak = Math.max(...creators.flatMap(([key]) => [
    ...scope[key].actual_histogram, ...scope[key].score_histogram.map(v => v / orders),
  ])) / scope.reader_cases;
  const maximum = Math.ceil(peak * 5) / 5;
  const detail = creators.map(([key, name]) => {
    const value = count(scope[key], score);
    return { key, name, number: uniform ? expected(value) : n(value), share: rate(value / scope.reader_cases) };
  });
  return <section className="order-frequency">
    <div className="between">
      <h4>Words solved</h4>
      <div role="group" className="segment" aria-label="Score distribution by clue order">
        {weights.map(([key, label]) => <button type="button" key={key}
          onClick={() => select(key)} aria-pressed={key === mode}>{label}</button>)}
      </div>
    </div>
    <div className="order-frequency-plot">
      <div aria-hidden="true"><span>{pct(maximum)}</span><span>{pct(maximum / 2)}</span><span>0%</span></div>
      <div>
        <div className="order-frequency-bars" aria-hidden="true">
          {scope.fixed.actual_histogram.map((_, i) => <div key={i} className={target(i) ? "target" : undefined}
            data-selected={score === i || undefined}>
            <span>{creators.map(([key]) => <i key={key} className={key}
              style={{ height: pct(count(scope[key], i) / scope.reader_cases / maximum, 5) }} />)}</span>
            <b>{i}</b>
          </div>)}
        </div>
        <Slider label="Words solved in the order study" min={0} max={8} value={score} onChange={choose}
          valueText={`${score} solved. ${uniform ? "Expected" : "Recorded"} scores. ${detail.map(item =>
            `${item.name} ${item.number}, ${item.share}`).join(". ")}`} />
      </div>
    </div>
    <div className="order-frequency-values">
      <h4>{score} solved</h4>
      {detail.map(item => <span key={item.key}><i className={item.key} />{item.name}
        {" "}<b>{item.share}</b> ({item.number})</span>)}
    </div>
    <p className="quiet">{uniform ? "Expected" : "Recorded"} counts out of {n(scope.reader_cases)} reader scores per creator.</p>
  </section>;
}

function Measures({ scope, title, rows }: {
  scope: OrderScope; title: string; rows: [string, (side: Side) => string][];
}) {
  return <table>
    <thead><tr><th>{title}</th><th>Fixed</th><th>Learning</th></tr></thead>
    <tbody>{rows.map(([name, value]) => <tr key={name}><th scope="row">{name}</th>
      {creators.map(([key]) => <td key={key}>{value(scope[key])}</td>)}</tr>)}</tbody>
  </table>;
}

function Details({ scope, individual }: { scope: OrderScope; individual: boolean }) {
  const successes = (value: number) => `${n(value)} (${rate(value / scope.pairs)})`;
  return <>
    <Disclosure title={individual ? "Could this reader reach 5–6?" : "Could all three reach 5–6 together?"}>
      <p>{individual ? "Count puzzles where this reader solves five or six words." :
        "All three readers must solve five or six words on the same puzzle."} Each creator has {n(scope.pairs)} puzzles.</p>
      <Measures title="In range" scope={scope} rows={[
        ["Recorded", side => successes(side.actual_joint)],
        ["Uniform expectation", side => rate(side.uniform_joint_rate)],
        ["Attainable", side => successes(side.joint_possible)],
      ]} />
      <p>{individual ? "Attainable means at least one order works." :
        "Attainable means each reader had an order that worked, even if their orders differed. Uniform multiplies the three independent chances on each puzzle, then averages over puzzles."}</p>
      <Measures title="Orders reaching 5–6" scope={scope} rows={[
        ["Every order", side => n(side.every_order)],
        ["Some orders", side => n(side.order_dependent)],
        ["No order", side => n(side.no_order)],
        ["Of those, maximum below 5", side => n(side.low)],
        ["Of those, minimum above 6", side => n(side.high)],
      ]} />
      <p className="quiet">These counts use all {n(scope.reader_cases)} reader and puzzle combinations per creator.</p>
    </Disclosure>
    <Disclosure title="Crossings and stops">
      <p>Confirming correct letters can unlock more answers. The maximum uses hindsight and may overshoot six.</p>
      <Measures title="Correct entries" scope={scope} rows={[
        ["Without crossings", side => n(side.first_wave)],
        ["Added by crossings", side => n(side.crossing_hits)],
        ["Maximum", side => n(side.ceiling_hits)],
        ["Recorded", side => n(side.actual_hits)],
        ["Gap to maximum", side => n(side.gap_to_max)],
      ]} />
      <Measures title="Uniform orders" scope={scope} rows={[
        ["Reached the miss limit", side => rate(side.uniform_stop_rate)],
        ["Stopped before clue 8", side => rate(side.uniform_early_stop_rate)],
        ["Mean untried per reader", side => side.uniform_mean_untried.toFixed(4)],
      ]} />
      <p className="quiet">The reader can also reach the miss limit on the eighth clue.</p>
    </Disclosure>
  </>;
}

export function ClueOrderStudy({ data }: { data: OrderStudy }) {
  const [filter, set] = useState("all");
  const individual = PEOPLE.includes(filter as Person);
  const scope = individual ? data.readers[filter as Person] : data.dates[filter] ?? data.overall;
  return <div className="order-study">
    <h3>Does learning help across clue orders?</h3>
    <div className="between">
      <Select aria-label="Clue order results for" value={filter} onChange={e => set(e.target.value)}>
        <option value="all">All readers and dates</option>
        <optgroup label="Reader">{PEOPLE.map(who =>
          <option key={who} value={who}>{PERSON[who].name}</option>)}</optgroup>
        <optgroup label="Practice date">{Object.keys(data.dates).sort().map(date =>
          <option key={date} value={date}>{when(date)}</option>)}</optgroup>
      </Select>
      <span className="quiet">{n(scope.pairs)} pairs · Rounds 2–5</span>
    </div>
    <p role="status">{finding(scope)}</p>
    <table aria-label="Mean distance from 5–6 in words per reader">
      <thead><tr><th>Order</th><th>Fixed</th><th>Learning</th><th>Change</th></tr></thead>
      <tbody>{weights.map(([key, name]) => {
        const delta = scope[`${key}_delta`];
        return <tr key={key}><th scope="row">{name}</th>
          {creators.map(([side]) => <td key={side}>{distance(scope[side][`${key}_distance`])}</td>)}
          <td className={delta < 0 ? "better" : delta > 0 ? "worse" : ""}>{delta > 0 && "+"}{distance(delta)}</td>
        </tr>;
      })}</tbody>
    </table>
    <p className="quiet">Change is learning minus fixed, in words outside 5–6 per reader.
      Uniform gives all {n(data.orders_per_reader)} orders equal weight, independently for each reader.</p>
    <Scores scope={scope} orders={data.orders_per_reader} />
    <Details scope={scope} individual={individual} />
  </div>;
}
