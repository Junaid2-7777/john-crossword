import { ArrowUpRight, Download, Split } from "lucide-react";
import { useState } from "react";
import { CELL, href, n, pct, useApp, when } from "@/lib/local";
import { CELLS, type Cell } from "@/lib/model";
import { Disclosure, Fingerprint } from "./ui";

const others = ["access", "overall", "fixed"] as const;
const all = ["groups", ...others] as const;
type Comparison = typeof others[number];
type Setting = typeof all[number];
type Count = {
  mean_distance: number; below: number; in_band: number; above: number; unique_puzzles: number;
  plays: number; joint: number; gave_up: number; early: number; skipped: number;
};
type Contrast = { changed: number; closer: number; tied: number; worse: number; mean_distance_delta: number };
type Scope = {
  pairs: number; actual_plays: number; actual_attempts: number; arms: Record<Setting, Count>;
  contrasts: Record<Comparison, Contrast>;
};
export type TransferResult = {
  digest: string; schedule: string; freeze: string; rates: Record<Setting, Record<Cell, number>>;
  searches: { layouts: number; fallback: number; reuse: number };
  summary: { overall: Scope; dates: Record<string, Scope> };
};
const label = { groups: "Five groups", access: "By access", overall: "Overall", fixed: "Fixed" };
const note = {
  access: "Pool hits separately for full text and headlines.",
  overall: "Use the overall hit fraction across all training guesses.",
  fixed: "Keep the original estimates before training.",
};

export function Transfer({ value }: { value: TransferResult }) {
  const { mark, boot, show } = useApp();
  const [date, select] = useState("");
  const [compare, choose] = useState<Comparison>("access");
  const { dates, overall } = value.summary;
  const active = dates[date] ?? overall;
  const days = Object.keys(dates).sort();
  const span = Math.max(.001, ...[overall, ...Object.values(dates)].flatMap(
    row => all.map(k => row.arms[k].mean_distance)));
  const pairing = active.contrasts[compare];
  const delta = pairing.mean_distance_delta;
  const results = [active.arms.groups, active.arms[compare]];
  return <section className="study-block">
    <h3><Split />Two extra dates</h3>
    <p>Did tracking results by clue type help? Compare the trained creator with three simpler ways to use the same five rounds.</p>
    <div className="segment" role="group" aria-label="Extra dates">
      {["", ...days].map(day => <button type="button" key={day} aria-pressed={day === date}
        onClick={() => select(day)}>{day ? when(day, "tiny") : "Both dates"}</button>)}
    </div>
    <div className="transfer-bars" aria-label="Mean words outside the target" role="group">
      {all.map(key => {
        const distance = active.arms[key].mean_distance;
        return <div className="budget-row" key={key}>
          <span>{label[key]}</span><div aria-hidden><i style={{ width: pct(distance / span, 4) }} /></div>
          <b>{distance.toFixed(4)}</b>
        </div>;
      })}
    </div>
    <p className="quiet">Mean words outside 5–6 per reader. Lower is better.</p>
    <Disclosure title="Compare forecasts and scores">
      <div className="transfer-detail explore-study">
        <h4>Five groups compared with</h4>
        <div className="segment" role="group" aria-label="Compare the five groups with">
          {others.map(key => <button key={key} aria-pressed={compare === key} type="button"
            onClick={() => choose(key)}>{label[key]}</button>)}
        </div>
        <p>{note[compare]} {compare !== "fixed" && "Keep each group’s starting estimate and number of attempts."}</p>
        <div className="study-detail" role="status">
          <h4>{delta ? `Five groups averaged ${Math.abs(delta).toFixed(4)} words ${delta < 0 ? "closer to" : "farther from"} the target` :
            "The two settings had the same mean distance"}</h4>
          <p>Across {n(active.pairs)} pairs, {n(pairing.closer)} were closer, {n(pairing.tied)} tied and {n(pairing.worse)} were farther away.
            {" "}The chosen puzzle changed {n(pairing.changed)} times.</p>
        </div>
        <table>
          <thead><tr><th scope="col">Outcome</th><th scope="col">Five groups</th><th scope="col">{label[compare]}</th></tr></thead>
          <tbody>
            {([["All three in range", "joint"], ["Distinct puzzles", "unique_puzzles"], ["Reader scores", "plays"],
              ["Below 5", "below"], ["In range", "in_band"], ["Above 6", "above"],
              ["Reached miss limit", "gave_up"], ["Stopped early", "early"], ["Skipped clues", "skipped"]] as const)
              .map(([title, field]) => <tr key={field}><th scope="row">{title}</th>
                {results.map((entry, i) => <td key={i}>{n(entry[field])}</td>)}</tr>)}
          </tbody>
        </table>
        <p className="quiet">A reader can reach the miss limit on the last clue. Only an earlier stop leaves untried clues.</p>
        <table>
          <thead><tr><th scope="col">Hit forecasts</th><th scope="col">Five groups</th><th scope="col">{label[compare]}</th></tr></thead>
          <tbody>
            {CELLS.map(key => <tr key={key}><th scope="row">{CELL[key]}</th>
              <td>{pct(value.rates.groups[key], 1)}</td><td>{pct(value.rates[compare][key], 1)}</td></tr>)}
          </tbody>
        </table>
        <p>All choices were saved before play. Scores on these extra dates never feed back into the creator.
          The searches reuse the same news, so each date supplies one edition.</p>
        <p>Shared boards count once within a pair. The four settings used {n(active.actual_plays)} reader sessions and {n(active.actual_attempts)} attempts for this selection.</p>
        {days.map(day => <a className="text-action" href={href("news", mark, day)} key={day} onClick={() => show(null)}>
          {when(day, "short")} · {n(boot.library.editions.find(e => e.date === day)!.articles)} articles<ArrowUpRight /></a>)}
        <p className="quiet">Across both dates, the searches returned {n(value.searches.layouts)} layouts including repeats.
          {" "}{n(value.searches.fallback)} searches relaxed a constraint and {n(value.searches.reuse)} reused the first pool.</p>
        <Fingerprint label="Rates before collection" text={value.freeze} />
        <Fingerprint label="Choices before play" text={value.schedule} />
        <Fingerprint label="Extra scores" text={value.digest} />
        <a className="text-action" href="/api/results/transfer.json" download><Download />Every comparison · JSON</a>
        <code>python -B -m tools.transfer_study --check</code>
      </div>
    </Disclosure>
  </section>;
}
