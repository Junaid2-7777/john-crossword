import { href, n, pct, PERSON, signed, target, when } from "@/lib/local";
import { PEOPLE, type Row, type Run } from "@/lib/model";
import { Slider } from "./range";

export type RoundCursor = { index: number; choose: (index: number) => void };

export function PairedScores({ run, rounds, cursor }: { run: Run; rounds: Row[]; cursor: RoundCursor }) {
  const row = rounds[cursor.index];
  const label = run.kind === "audit" ? "Trained" : "Learning";
  const position = run.kind === "audit" ? "Puzzle" : "Round";
  const fixed = row.control_scores!;
  const inRange = PEOPLE.filter(person => target(fixed[person])).length;
  return <div className="paired-scores">
    <div className="between">
      <strong>{position} {cursor.index + 1} of {rounds.length}</strong>
      <span className="quiet">{run.kind === "suite" && `Trial ${n(row.trial)} · `}{when(row.date)}</span>
    </div>
    <Slider label="Compare reader scores" min={1} max={rounds.length} value={cursor.index + 1}
      valueText={`${position} ${cursor.index + 1}, ${when(row.date)}, ${label} ${row.in_band} of 3 in target, Control ${inRange} of 3`}
      onChange={value => cursor.choose(value - 1)} />
    <table aria-label="Reader scores and replay links">
      <thead><tr>
        <th>Reader</th>
        <th><span className="sr-only">Words solved</span><div className="paired-scale" aria-hidden="true">
          <span>0</span><span>5–6</span><span>8</span>
        </div></th>
        <th><i className="control-dot" />Control</th>
        <th><i className="learning-dot" />{label}</th>
      </tr></thead>
      <tbody>{PEOPLE.map(who => {
        const a = row.scores[who], c = fixed[who];
        return <tr key={who}>
          <th scope="row">{PERSON[who].label}</th>
          <td>
            <div className="paired-track" aria-hidden="true">
              <span style={{ left: pct(Math.min(a, c) / 8, 1), width: pct(Math.abs(a - c) / 8, 1) }} />
              <i className="control-dot" style={{ left: pct(c / 8, 1) }} />
              <i className="learning-dot" style={{ left: pct(a / 8, 1) }} />
            </div>
          </td>
          {[c, a].map((score, i) => <td key={i}>
            <a className={target(score) ? "in-target" : undefined}
              href={href("replay", { run: run.id, position: row.position, control: i === 0 }) + "/" + who}>
              <span className="sr-only">Replay {i ? label : "Control"}, {PERSON[who].label}, </span>
              {score}<span className="sr-only"> solved{target(score) && ", in target"}</span>
            </a>
          </td>)}
        </tr>;
      })}</tbody>
    </table>
    <p className="quiet">Select a score to replay. Green marks the target.</p>
    {row.delta !== null && <p className="paired-delta" role="status">
      <strong className={row.delta < 0 ? "better" : row.delta > 0 ? "worse" : ""}>{signed(row.delta, 3)}</strong>
      <span>Mean change in distance from 5–6</span>
    </p>}
  </div>;
}
