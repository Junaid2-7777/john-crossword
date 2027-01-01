import { ArrowUpRight, ChevronDown, Download, Split } from "lucide-react";
import { Fragment, useState } from "react";
import { CELL, href, n, pct, PERSON, target, useApp, useData, when } from "@/lib/local";
import { CELLS, PEOPLE, type Cell, type Person } from "@/lib/model";
import { Disclosure, Fingerprint, Problem, ReaderIcon, Remote } from "./ui";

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

type Search = {
  date: string; picks: Record<Setting, string>; boards: Record<string, { scores: number[] }>;
};
export type TransferLog = { digest: string; readers: Person[]; rows: Search[] };
type Filter = { setting: "groups" | "other"; count: number };
type ReaderProps = { date: string; compare: Comparison; pairs: number; digest: string };
const counts = [0, 1, 2, 3] as const;
const categories = ["groups", "other"] as const;

function hasScores(row: Search, key: Setting) {
  const id = row?.picks?.[key];
  const scores = row?.boards?.[id]?.scores;
  return !!id && Array.isArray(scores) && scores.length === PEOPLE.length &&
    scores.every(s => Number.isInteger(s) && s >= 0 && s <= 8);
}

function pick(row: Search, key: Setting) {
  const id = row.picks[key];
  const scores = row.boards[id].scores;
  return { board: row.date + "/" + id, scores, count: scores.filter(target).length };
}

function ReaderCounts({ data, date, compare, pairs, digest, retry }: ReaderProps & { data: TransferLog; retry: () => void }) {
  const [filter, setFilter] = useState<Filter | null>(null);
  const settings = { groups: label.groups, other: label[compare] };
  const source = Array.isArray(data?.rows) ? data.rows.filter(row => !date || row?.date === date) : [];
  if (data?.digest !== digest || source.length !== pairs || !pairs || !Array.isArray(data.readers) ||
    data.readers.length !== PEOPLE.length || !PEOPLE.every(who => data.readers.includes(who)) ||
    !source.every(row => row?.date && hasScores(row, "groups") && hasScores(row, compare))) {
    return <Problem retry={retry}>The search records do not match the results shown here.</Problem>;
  }
  const rows = source.map(row => ({ groups: pick(row, "groups"), other: pick(row, compare) }));
  // Apply a single condition to the *pair*. Filtering each column separately would compare different searches.
  const sample = filter ? rows.filter(row => row[filter.setting].count === filter.count) : rows;
  const condition = filter && settings[filter.setting] + " put " + filter.count +
    (filter.count === 1 ? " reader" : " readers") + " in range";
  return <>
    <p className="quiet">Choose a count to compare both settings on the same searches.</p>
    <table className="joint-counts" aria-label="Readers in range per search">
      <thead><tr><th scope="col">Readers in range</th>
        {categories.map(key => <th key={key} scope="col">{settings[key]}</th>)}</tr></thead>
      <tbody>{counts.map(count => <tr key={count}>
        <th scope="row">{count} of 3</th>
        {categories.map(key => {
          const total = rows.filter(row => row[key].count === count).length;
          return <td key={key}><button type="button" onClick={() => setFilter({ setting: key, count })}
            aria-pressed={filter?.count === count && filter.setting === key}
            aria-label={settings[key] + ", " + count + " of 3 in range, " + total + " searches"}>
            <span aria-hidden="true"><i style={{ width: pct(total / rows.length, 3) }} /></span>
            <b>{n(total)}</b>
          </button></td>;
        })}
      </tr>)}</tbody>
      <tfoot><tr><th scope="row">Distinct boards with all 3</th>
        {categories.map(key => <td key={key}>{n(new Set(rows.filter(row => row[key].count === 3)
          .map(row => row[key].board)).size)}</td>)}</tr></tfoot>
    </table>
    <p className="quiet">A board can appear in many searches. Distinct boards count once per date.</p>
    <div className="between joint-selection">
      <strong role="status" aria-atomic="true">{!filter ? "All " + n(sample.length) + " paired searches" :
        !sample.length ? "No searches where " + condition :
        "Same " + n(sample.length) + (sample.length === 1 ? " search" : " searches") + " where " + condition}</strong>
      <button type="button" className="small-button" aria-pressed={!filter} onClick={() => setFilter(null)}>All pairs</button>
    </div>
    {sample.length ? <table className="joint-readers" aria-label="Reader scores on matching pairs">
      <colgroup span={1} /><colgroup span={3} /><colgroup span={3} />
      <thead>
        <tr><th rowSpan={2} scope="col">Reader</th>
          {categories.map(key => <th key={key} scope="colgroup" colSpan={3}>{settings[key]}</th>)}</tr>
        <tr>{categories.map(key => <Fragment key={key}>
          <th scope="col">0–4</th><th scope="col">5–6</th><th scope="col">7–8</th>
        </Fragment>)}</tr>
      </thead>
      <tbody>{PEOPLE.map(who => {
        const index = data.readers.indexOf(who);
        return <tr key={who}><th scope="row"><ReaderIcon who={who} /> {PERSON[who].label}</th>
          {categories.map(key => {
            const scores = sample.map(row => row[key].scores[index]);
            return <Fragment key={key}>
              <td>{n(scores.filter(s => s < 5).length)}</td>
              <td className="inside">{n(scores.filter(target).length)}</td>
              <td>{n(scores.filter(s => s > 6).length)}</td>
            </Fragment>;
          })}</tr>;
      })}</tbody>
    </table> : <p className="quiet">Choose another count or select All pairs to see reader scores.</p>}
  </>;
}

function ReaderBreakdown(props: ReaderProps) {
  const [requested, request] = useState(false);
  const log = useData<TransferLog>(requested ? "/api/results/transfer.json" : null);
  return <details className="disclosure joint-breakdown" onToggle={event => {
    if (event.currentTarget.open) {
      request(true);
      event.currentTarget.scrollIntoView({ block: "start", behavior: "instant" });
    }
  }}>
    <summary><span>Who reached 5–6 together?</span>
      <small>{props.date ? when(props.date, "tiny") : "Both dates"} · {n(props.pairs)} pairs</small><ChevronDown /></summary>
    <div>{requested && <Remote value={log} pending="Reading the paired searches…">
      {data => <ReaderCounts {...props} data={data} retry={log.retry} />}
    </Remote>}</div>
  </details>;
}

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
  return <section className="study-block" aria-label="Two extra dates">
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
        <ReaderBreakdown date={date} compare={compare} pairs={active.pairs} digest={value.digest} />
        <table>
          <thead><tr><th scope="col">Outcome · all {n(active.pairs)} pairs</th><th scope="col">Five groups</th><th scope="col">{label[compare]}</th></tr></thead>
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
