import { Target } from "lucide-react";
import { useState } from "react";
import { n, pct, signed, target } from "@/lib/local";
import type { Side, Summary } from "@/lib/model";
import { comparison, ComparisonRounds, recordedRounds, type RoundScope } from "./comparison-rounds";

const share = (side: Side, score: number) => side.solved_histogram[score] / side.plays;

export function ScoreComparison({ summary, round }: { summary: Summary; round: number }) {
  const rounds = recordedRounds(summary);
  const [scope, set] = useState<RoundScope>({
    mode: rounds.length > 1 && rounds.includes(round) ? "round" : "all", round,
  });
  const [pinned, pin] = useState<number | null>(null);
  const [preview, inspect] = useState<number | null>(null);
  const active = preview ?? pinned;
  const data = comparison(summary, scope);
  if (!data) return null;
  const { adaptive, control } = data;
  // The common percentage scale stays fixed as the denominator changes between views.
  const sides = [summary.adaptive, summary.control, summary.matched?.adaptive, summary.matched?.control,
    ...(summary.rounds || []).flatMap(pair => [pair.adaptive, pair.control])];
  const peak = Math.max(...sides.flatMap(side => side?.plays ? side.solved_histogram.map(v => v / side.plays) : []));
  const ceiling = Math.max(.2, Math.ceil(peak * 5) / 5);
  const count = (side: Side) => active === null ? side.in_band : side.solved_histogram[active];
  const rate = (side: Side) => count(side) / side.plays;
  const difference = (rate(adaptive) - rate(control)) * 100;
  const context = scope.mode === "all" ? "All rounds" : scope.mode === "matched" ? "Rounds 2–5" : `Round ${scope.round}`;
  return <section className="observed" aria-label="Observed score distribution">
    <div className="between observed-head">
      <h2>Words solved <span className="quiet">Across all trials</span></h2>
      <ComparisonRounds label="Score distribution" rounds={rounds} scope={scope} set={set}
        matched={!!summary.matched?.pairs} />
    </div>
    <div className="observed-body">
      <div className="observed-plot" role="group" aria-label="Correct entries out of eight"
        onMouseLeave={() => inspect(null)}>
        <div className="observed-key" aria-hidden="true">
          <div><span>{pct(ceiling)}</span><span>{pct(ceiling / 2)}</span><span>0%</span></div>
          <strong>Solved</strong>
          <span><i className="learned" />Learning</span>
          <span><i className="fixed" />Control</span>
        </div>
        {adaptive.solved_histogram.map((v, i) => <button key={i} type="button" aria-pressed={pinned === i}
            className={target(i) ? "in-target" : ""}
            onMouseEnter={() => inspect(i)} onClick={() => { pin(pinned === i ? null : i); inspect(null); }}>
            <span className="observed-bars" aria-hidden="true">
              <i className="learned" style={{ height: pct(share(adaptive, i) / ceiling, 5) }} />
              <i className="fixed" style={{ height: pct(share(control, i) / ceiling, 5) }} />
            </span>
            <strong>{i}<span className="sr-only"> solved.</span></strong>
            <span><span className="sr-only">Learning </span>{n(v)}
              <span className="sr-only"> ({pct(share(adaptive, i), 1)}).</span></span>
            <span><span className="sr-only">Control </span>{n(control.solved_histogram[i])}
              <span className="sr-only"> ({pct(share(control, i), 1)}).</span></span>
          </button>)}
      </div>
      <div className="observed-detail">
        <div className="between">
          <h3>{active ?? "5–6"} solved</h3>
          <button type="button" className="text-action" onClick={() => pin(null)}
            aria-pressed={pinned === null}><Target />5–6 target</button>
        </div>
        <div role="status" aria-atomic="true">
          <span className="sr-only">{context}, {active ?? "5–6"} solved. </span>
          <dl>
            {[adaptive, control].map((side, i) => <div key={i}>
              <dt>{i ? "Control" : "Learning"}</dt>
              <dd><span>{n(count(side))} of {n(side.plays)}</span><b>{pct(rate(side), 1)}</b></dd>
            </div>)}
          </dl>
          <p><strong>{signed(difference, 1)}</strong> percentage points</p>
        </div>
        <p className="quiet">{context} · {n(data.pairs)} {data.pairs === 1 ? "puzzle pair" : "puzzle pairs"}</p>
      </div>
    </div>
  </section>;
}
