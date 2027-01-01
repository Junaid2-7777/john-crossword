import { useState } from "react";
import { PEOPLE, type ScorePair, type Summary } from "@/lib/model";
import { n, pct, PERSON } from "@/lib/local";
import { ReaderIcon } from "./ui";

const bands = [
  { label: "0–4", min: 0, max: 4 },
  { label: "5–6 target", min: 5, max: 6 },
  { label: "7–8", min: 7, max: 8 },
];

// Older runs and partial updates can omit the per-score counts.
function comparable(pair?: ScorePair): pair is ScorePair {
  return !!pair && [pair.adaptive, pair.control].every(side =>
    side?.plays > 0 && side.solved_histogram?.length === 9 &&
    side.solved_histogram.reduce((sum, v) => sum + v, 0) === side.plays);
}

function Share({ side, index, label }: { side: ScorePair["adaptive"]; index: number; label: string }) {
  const { min, max } = bands[index];
  const count = side.solved_histogram.slice(min, max + 1).reduce((total, v) => total + v, 0);
  const fraction = count / side.plays;
  return <div className="score-share">
    <span><span className="sr-only">{label} </span>{n(count)} / {n(side.plays)}</span>
    <b>{pct(fraction, 1)}</b>
    <span className="run-axis" aria-hidden="true"><i style={{ width: `${100 * fraction}%` }} /></span>
  </div>;
}

function Columns({ pair, index }: { pair: ScorePair; index: number }) {
  return <>
    <Share side={pair.adaptive} label="Learning" index={index} />
    <Share side={pair.control} label="Control" index={index} />
  </>;
}

/** Rates cover all recorded rounds, including each trial's shared first choice. */
export function ScoreBands({ readers, aggregate }: { readers?: Summary["personas"]; aggregate?: ScorePair }) {
  const [index, select] = useState(1);
  const perReader = PEOPLE.flatMap(who => {
    const pair = readers?.[who];
    return comparable(pair) ? [{ who, pair }] : [];
  });
  if (!comparable(aggregate) && perReader.length !== PEOPLE.length) return null;
  return <section className={`score-bands ${aggregate ? "combined" : ""}`} aria-label="Plays by score">
    <div className="between">
      <h3>Plays by score</h3>
      <div className="segment" role="group" aria-label="Number solved">
        {bands.map(({ label }, i) => <button type="button" key={label} onClick={() => select(i)}
          aria-pressed={index === i}>{label}</button>)}
      </div>
    </div>
    <div className="score-columns">
      {!aggregate && <span>All rounds</span>}
      <span>Learning</span><span>Control</span>
    </div>
    <div aria-live={aggregate ? "off" : "polite"} aria-atomic="true">
      {aggregate ? <div className="score-columns"><Columns pair={aggregate} index={index} /></div> :
        perReader.map(({ who, pair }) => <div className="score-columns" key={who}>
          <span className="score-name"><ReaderIcon who={who} />{PERSON[who].label}</span>
          <Columns pair={pair} index={index} />
        </div>)}
    </div>
  </section>;
}
