import { ArrowUpRight, Check } from "lucide-react";
import { useState } from "react";
import { href, pct, PERSON, signed, useApp, when } from "@/lib/local";
import { PEOPLE, type Kind, type PerReader, type Person } from "@/lib/model";
import { Disclosure, ReaderIcon } from "./ui";

type Play = { solved: number; attempts: number; outcome: number; initial: number; updated: number };
type Errors = { initial_error: number; updated_error: number; delta: number };
type Scope = Errors & { plays: number; in_band: number; all_in_band: number; mean_distance: number };
type Day = Scope & { date: string; position: number; readers: PerReader<Play> };
export type TargetReport = Scope & { dates: Day[] };

function direction(delta: number) {
  if (!delta) return "Same mean error";
  const value = Math.abs(delta);
  return "Mean error " + (delta < 0 ? "fell" : "rose") + (value < .000001 ? " by less than 0.000001" : " by " + value.toFixed(6));
}

function Dots({ play }: { play: Play }) {
  const { initial, updated } = play;
  return <span className="target-track" aria-hidden="true">
    <i style={{ left: pct(Math.min(initial, updated), 4), width: pct(Math.abs(initial - updated), 4) }} />
    <span className="target-initial" style={{ left: pct(initial, 4) }} />
    <span className="target-updated" style={{ left: pct(updated, 4) }} />
  </span>;
}

function ReaderPlot({ day, selected, select, label }: {
  day: Day; selected: Person; select: (who: Person) => void; label: string;
}) {
  return <div className="target-plot" role="group" aria-label={"Reader forecasts for " + when(day.date)}>
    <div className="target-row" aria-hidden="true">
      <span>Reader</span>
      <span className="target-axis"><span>0%</span><span>50%</span><span>100%</span></span>
      <span><i className="target-initial" />Initial</span>
      <span><i className="target-updated" />{label}</span>
      <span>Solved</span>
    </div>
    {PEOPLE.map(who => {
      const play = day.readers[who];
      return <button type="button" className="target-row" key={who} aria-pressed={who === selected}
        onClick={() => select(who)}>
        <span><ReaderIcon who={who} />{PERSON[who].label}</span>{" "}
        <Dots play={play} />
        <span title={"Initial probability " + play.initial.toFixed(6)}>
          <span className="sr-only">Initial chance </span>{pct(play.initial, 2)}</span>{" "}
        <span title={label + " probability " + play.updated.toFixed(6)}>
          <span className="sr-only">{label} chance </span>{pct(play.updated, 2)}</span>{" "}
        <span className={play.outcome ? "right" : ""}>{play.solved}
          {play.outcome === 1 && <Check aria-hidden="true" />}
          <span className="sr-only"> solved, {play.outcome ? "in range" : "outside range"}</span>
        </span>
      </button>;
    })}
  </div>;
}

function ErrorRow({ name, result }: { name: string; result: Errors }) {
  const { initial_error, updated_error, delta } = result;
  return <tr><th scope="row">{name}</th>
    <td>{initial_error.toFixed(6)}</td><td>{updated_error.toFixed(6)}</td>
    <td className={delta < 0 ? "better" : delta > 0 ? "worse" : ""}>{signed(delta, 6)}</td>
  </tr>;
}

export function TargetForecast({ data, run, kind }: { data?: TargetReport; run: string; kind: Kind }) {
  const { show } = useApp();
  const [index, choose] = useState(0);
  const [who, select] = useState<Person>("sports_fan");
  if (!data?.dates.length) return null;
  const training = kind === "training";
  const label = training ? "Updated" : "Trained";
  const day = data.dates[index];
  const edition = when(day.date, "tiny");
  const play = day.readers[who];
  const initial = (play.initial - play.outcome) ** 2;
  const updated = (play.updated - play.outcome) ** 2;
  const link = href("replay", { run, position: day.position }) + "/" + who + "/" + play.attempts;
  return <div className="target-check">
    <Disclosure title="Forecast for 5–6 solves" detail={direction(data.delta)} reveal>
      <p>The creator saved two forecasts per reader before play on each {training ? "learning" : kind === "audit" ? "follow-up" : "final"} puzzle.
        {" "}{training ? "Updates used earlier rounds only." : "Trained rates stayed fixed after round five."}
        {" "}Both forecasts use the same board. This check excludes control puzzles and individual guesses.</p>
      <div className="segment target-dates" role="group" aria-label="Select a forecast date">
        {data.dates.map((row, i) => <button type="button" key={row.position} aria-pressed={index === i}
          onClick={() => choose(i)}>{when(row.date, "tiny")}</button>)}
      </div>
      <ReaderPlot day={day} selected={who} select={select} label={label} />
      <div className="between target-result">
        <div role="status" aria-atomic="true">
          <strong>{PERSON[who].label} · {edition}</strong>
          <span>{play.solved} solved in {play.attempts} attempts · {play.outcome ? "In range (1)" : "Outside range (0)"}</span>
          <span className="sr-only">Initial chance {pct(play.initial, 2)}. {label} chance {pct(play.updated, 2)}. Squared error change {signed(updated - initial, 6)}.</span>
        </div>
        <a className="text-action" href={link} onClick={() => show(null)}>
          Replay<span className="sr-only"> {PERSON[who].label} on {when(day.date)}</span><ArrowUpRight />
        </a>
      </div>
      <table className="target-errors" aria-label="Squared error for solving 5 or 6">
        <thead><tr><th scope="col">Squared error</th><th scope="col">Initial</th>
          <th scope="col">{label}</th><th scope="col">Change</th></tr></thead>
        <tbody>
          <ErrorRow name={"All " + data.plays + " plays"} result={data} />
          <ErrorRow name={edition + " · all readers"} result={day} />
          <ErrorRow name={edition + " · " + PERSON[who].label} result={{
            initial_error: initial, updated_error: updated, delta: updated - initial,
          }} />
        </tbody>
      </table>
      <p className="quiet">Use 1 for 5–6 solves and 0 otherwise. Error is the squared gap between the result and the forecast probability.
        Every play counts equally, including early stops. A negative change means lower error.</p>
    </Disclosure>
  </div>;
}
