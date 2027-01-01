import { useState } from "react";
import { n, pct, signed } from "@/lib/local";
import type { Summary } from "@/lib/model";

type Data = NonNullable<Summary["calibration"]>;
const ticks = [0, .25, .5, .75, 1];
const x = (chance: number) => 46 + chance * 286;
const y = (chance: number) => 314 - chance * 286;

export function Calibration({ data }: { data: Data }) {
  const [side, select] = useState<keyof Data>("adaptive");
  const [lower, pick] = useState<number>();
  const source = data[side] ?? data.adaptive;
  const bins = source.bins.filter((bin): bin is typeof bin & { mean_probability: number; hit_rate: number } =>
    bin.attempts > 0 && bin.mean_probability !== null && bin.hit_rate !== null);
  const active = bins.find(bin => bin.lower === lower) ?? [...bins].sort((a, b) => b.attempts - a.attempts)[0];
  const name = side === "adaptive" ? "Updated rates" : "Initial rates";
  return <div className="calibration">
    <div className="between">
      <h3>Predictions and observed hits</h3>
      {data.frozen && <div className="segment" role="group" aria-label="Calibration source">
        <button type="button" aria-pressed={side === "adaptive"} onClick={() => select("adaptive")}>Updated rates</button>
        <button type="button" aria-pressed={side === "frozen"} onClick={() => select("frozen")}>Initial rates</button>
      </div>}
    </div>
    {active ? <>
      <p>{n(source.attempts)} attempts on the learning puzzles. The average absolute gap,
        weighted by group size, was <b>{pct(source.expected_calibration_error, 1)}</b>.</p>
      <div className="calibration-body">
        <div>
          <svg viewBox="0 0 360 368" role="img"
            aria-label={`${name} calibration. Each point represents one row in the table. The diagonal marks perfect agreement.`}>
            <text x="46" y="14">Observed hits</text>
            {ticks.map(t => <g key={t}>
              <line x1={x(0)} x2={x(1)} y1={y(t)} y2={y(t)} />
              <line x1={x(t)} x2={x(t)} y1={y(0)} y2={y(1)} />
              <text x={x(t)} y="336" textAnchor="middle">{pct(t)}</text>
              <text x="38" y={y(t)} textAnchor="end" dominantBaseline="central">{pct(t)}</text>
            </g>)}
            <text x={x(.5)} y="362" textAnchor="middle">Predicted chance</text>
            <line className="agreement" x1={x(0)} x2={x(1)} y1={y(0)} y2={y(1)} />
            <line className="gap" x1={x(active.mean_probability)} x2={x(active.mean_probability)}
              y1={y(active.mean_probability)} y2={y(active.hit_rate)} />
            {bins.map(bin => <circle key={bin.lower} cx={x(bin.mean_probability)} cy={y(bin.hit_rate)}
              r={bin === active ? 7 : 4.5} className={bin === active ? "chosen" : ""} />)}
          </svg>
        </div>
        <div>
          <p className="quiet">Select a range to highlight it. Points above the dashed line had more hits than predicted.</p>
          <table><thead><tr><th>Range</th><th>Attempts</th><th>Predicted</th><th>Observed</th></tr></thead>
            <tbody>{bins.map(bin => <tr key={bin.lower}>
              <th><button type="button" aria-pressed={bin === active} onClick={() => pick(bin.lower)}>
                {pct(bin.lower)}–{pct(bin.upper)}
              </button></th>
              <td>{n(bin.attempts)}</td><td>{pct(bin.mean_probability, 1)}</td><td>{pct(bin.hit_rate, 1)}</td>
            </tr>)}</tbody>
          </table>
          <p role="status">{n(active.hits)} {active.hits === 1 ? "hit" : "hits"} in {n(active.attempts)}
            {" "}{active.attempts === 1 ? "attempt" : "attempts"} ·
            {" "}<b>{signed(100 * (active.hit_rate - active.mean_probability), 1)}</b> percentage points from forecast</p>
        </div>
      </div>
    </> : <p>No recorded attempts for this creator.</p>}
  </div>;
}
