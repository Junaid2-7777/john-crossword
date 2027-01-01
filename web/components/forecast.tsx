import { Check, ChevronLeft, ChevronRight, CircleDot, Minus, X } from "lucide-react";
import { useState } from "react";
import { pct, target } from "@/lib/local";
import type { Forecast } from "@/lib/model";
import { outcomes, type ScorePaths } from "@/lib/probability";
import { Disclosure, IconButton, Problem } from "./ui";

function percent(mass: number) {
  if (mass === 0) return "0%";
  if (mass < .0001) return "<0.01%";
  if (mass > .9999 && mass < 1) return ">99.99%";
  return pct(mass, mass < .01 || mass > .99 ? 2 : 1);
}

function Patterns({ paths, order, score, limit }: {
  paths: ScorePaths; order: string[]; score: number; limit: number;
}) {
  const [index, move] = useState(0);
  const { cases, mass, stopped } = paths;
  const branch = cases[index];
  return <div className="forecast-cases">
    <p>In the creator’s forecast, {cases.length === 1 ? "one sequence leads" : `${cases.length} sequences lead`} to {score} correct.
      {" "}Their total chance is {percent(mass)}. The reader can choose a different order.</p>
    <div className="between">
      <IconButton icon={ChevronLeft} label="More likely sequence" disabled={index === 0} onClick={() => move(index - 1)} />
      <span role="status">Sequence {index + 1} of {cases.length} · <b>{percent(branch.probability)}</b></span>
      <IconButton icon={ChevronRight} label="Less likely sequence" disabled={index + 1 === cases.length} onClick={() => move(index + 1)} />
    </div>
    <ol aria-label="Forecast sequence">
      {order.map((id, i) => {
        const mark = branch.pattern[i];
        const Icon = mark === "+" ? Check : mark === "-" ? X : Minus;
        return <li key={id} className={mark === "+" ? "hit" : mark === "-" ? "miss" : ""}>
          {id}<Icon aria-hidden /><span className="sr-only">{mark === "+" ? "Hit" : mark === "-" ? "Miss" : "Untried"}</span>
        </li>;
      })}
    </ol>
    <p>{branch.stop ?
      `The ${limit}-miss limit is reached on step ${branch.pattern.length}. ${branch.pattern.length < 8 ?
        "The remaining clues have no guesses." : "All eight clues were tried."}` :
      "Every clue is tried without reaching the miss limit."}</p>
    <p className="quiet">Sequences run from most to least likely. Each hit resets the miss count.
      The calculation multiplies the estimated chances of the hits and misses in order.
      {stopped > 0 && ` The chance of scoring ${score} and reaching the limit is ${percent(stopped)}.`}</p>
  </div>;
}

export function ScoreForecast({ current, initial, actual, limit }: {
  current: Forecast; initial: Forecast; actual: number; limit: number;
}) {
  const [score, choose] = useState(actual);
  const after = outcomes(current, limit);
  const before = outcomes(initial, limit);
  if (!after || !before) return <Problem>The score probabilities differ from the saved forecast.</Problem>;
  const changed = current.distribution.some((v, i) => Math.abs(initial.distribution[i] - v) > 1e-12);
  const peak = Math.max(...current.distribution, ...initial.distribution);
  const line = (v: number) => pct(Math.min(1, v / peak), 5);
  return <div className="score-forecast">
    <div className="between">
      <h4>Chance of each score</h4>
      <button type="button" className="text-action" onClick={() => choose(actual)}><CircleDot />Actual {actual}</button>
    </div>
    <div className="forecast-bars" role="group" aria-label="Probabilities by solved count">
      {after.map(({ mass }, solved) =>
        <button key={solved} type="button" aria-pressed={score === solved} onClick={() => choose(solved)}
          className={target(solved) ? "inside" : ""}
          aria-label={`${solved} correct, ${percent(mass)}${target(solved) ? ", in range" : ""}${solved === actual ? ", actual" : ""}`}
          title={`${solved} correct · ${percent(mass)}${changed ? " · Initially " + percent(before[solved].mass) : ""}`}>
          <span aria-hidden><i style={{ height: line(mass) }} />
            {changed && <em style={{ bottom: line(before[solved].mass) }} />}</span>
          <b>{solved}{solved === actual && <i />}</b>
        </button>)}
    </div>
    <div className="chance-readout" role="status">
      <span>{score} correct <b>{percent(after[score].mass)}</b></span>
      {changed && <span><i />Initial <b>{percent(before[score].mass)}</b></span>}
    </div>
    <Disclosure title="How was this chance calculated?">
      {changed && <p>Each dark tick shows the initial estimate for the same clues, before any learning.</p>}
      <Patterns key={score} paths={after[score]} score={score} limit={limit} order={current.order} />
    </Disclosure>
  </div>;
}
