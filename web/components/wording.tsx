import { BookOpen, ChevronLeft, ChevronRight, Download, Eye, EyeOff } from "lucide-react";
import { useLayoutEffect, useRef, useState } from "react";
import { n, pct, useApp, when } from "@/lib/local";
import type { Topic } from "@/lib/model";
import { Passage } from "./inspect";
import { Slider } from "./range";
import { Disclosure, Empty, External, IconButton, Select, TopicName } from "./ui";

const flags = { "-": "No flag", R: "Wording", S: "Specificity", RS: "Both concerns" };
const reviewers = ["A", "B"] as const;
type Mark = { flag: keyof typeof flags; note: string };
export type WordingEntry = {
  item: number; date: string; letters: number; clue: string; id: string; answer: string;
  article: string; url: string; excerpt: string; topic: Topic; A: Mark; B: Mark;
};
export type WordingReport = { original: WordingEntry[]; revision: WordingEntry[]; finals?: WordingEntry[] };
type Source = { entry: WordingEntry; label: string };
type Example = { entry: WordingEntry; sources: Source[] };
type View = "edits" | "practice" | "finals";
type Filter = [string, string, (record: Example) => boolean];
const concerns = (e: WordingEntry) => reviewers.filter(id => e[id].flag !== "-").length;
const clear = (e: WordingEntry) => !concerns(e);
const dated = (e: WordingEntry) => e.date + "/" + e.answer;
const differs = (e: WordingEntry) => e.A.flag !== e.B.flag;

function firstReads(sources: Source[]) {
  const items = new Map<number, Example>();
  for (const source of sources) {
    const { entry } = source;
    const found = items.get(entry.item);
    if (found) found.sources.push(source);
    else items.set(entry.item, { entry, sources: [source] });
  }
  return Array.from(items.values());
}

const editFilters: Filter[] = [
  ["cleared", "Flags cleared", r => !clear(r.sources[0].entry) && clear(r.entry)],
  ["raised", "Flag gained", r => clear(r.sources[0].entry) && !clear(r.entry)],
  ["both-clear", "Clear in both", r => r.sources.every(s => clear(s.entry))],
  ["both-flagged", "Flagged in both", r => r.sources.every(s => !clear(s.entry))],
];
const readFilters: Filter[] = [
  ["different", "Different marks", r => differs(r.entry)],
  ["one", "Only one flagged", r => concerns(r.entry) === 1],
  ["both", "Both flagged", r => concerns(r.entry) === 2],
  ["wording", "Wording · R", r => reviewers.some(id => r.entry[id].flag.includes("R"))],
  ["specific", "Specificity · S", r => reviewers.some(id => r.entry[id].flag.includes("S"))],
  ["clear", "No flags", r => clear(r.entry)],
];

function Comparison({ original, revision, edits }: WordingReport & { edits: Example[] }) {
  const lost = edits.filter(editFilters[0][2]).length;
  const gained = edits.filter(editFilters[1][2]).length;
  return <section className="wording-comparison" aria-label="Practice comparison">
    <h4>Practice clues with no flag from either review</h4>
    {[original, revision].map((sheet, i) => {
      const total = sheet.filter(clear).length;
      return <div className="budget-row" key={i}>
        <span>{i ? "Revised" : "Original"}</span>
        <div aria-hidden="true"><i style={{ width: pct(total / sheet.length, 4) }} /></div>
        <b>{n(total)} / {n(sheet.length)}</b>
      </div>;
    })}
    <p>Of {edits.length} edits for the same answer and date, <b>{lost} lost all flags</b> and <b>{gained} gained one.</b></p>
  </section>;
}

function FirstReadSummary({ rows, final }: { rows: Example[]; final: boolean }) {
  const totals = [0, 1, 2].map(count => rows.filter(r => concerns(r.entry) === count).length);
  return <section className="first-read-summary" aria-label="Distinct first reads">
    <h4>{rows.length} distinct {final ? "final" : "practice"} clues · Who raised a flag?</h4>
    <div className="review-distribution" aria-hidden="true">{totals.map((value, i) => <i key={i} style={{ flex: value }} />)}</div>
    <div className="between">{["Neither", "One review", "Both"].map((label, i) =>
      <span key={label}>{label} <b>{totals[i]}</b></span>)}</div>
  </section>;
}

// Emphasize the changed words without normalizing the stored spelling, spacing or punctuation.
function Revision({ text, before }: { text: string; before: string }) {
  const prior = Array.from(before.matchAll(/\S+/gu));
  const next = Array.from(text.matchAll(/\S+/gu));
  let start = 0, tail = 0;
  const common = Math.min(prior.length, next.length);
  while (start < common && prior[start][0] === next[start][0]) start++;
  while (tail + start < common && prior.at(-1 - tail)![0] === next.at(-1 - tail)![0]) tail++;
  if (!start && !tail || start + tail === next.length) return text;
  const a = next[start].index, last = next[next.length - 1 - tail];
  const b = last.index + last[0].length;
  return <>{text.slice(0, a)}<mark>{text.slice(a, b)}</mark>{text.slice(b)}</>;
}

function Notes({ entry, label }: Source) {
  return <section className="wording-notes">
    <h4>{label} · Item {entry.item}</h4>
    {reviewers.map(id => {
      const { flag, note } = entry[id];
      return <div key={id}>
        <div className="review-mark"><b>AI {id}</b>
          <span className={flag === "-" ? "clear" : "flagged"}><b>{flag}</b> {flags[flag]}</span>
        </div>
        <p>{note}</p>
      </div>;
    })}
    {differs(entry) && <strong className="review-dispute">{concerns(entry) === 1 ? "Only one review raised a flag." : "The flag types differ."}</strong>}
  </section>;
}

function StoryCredit({ sources }: { sources: Source[] }) {
  const { boot, open } = useApp();
  const parts = sources.filter(({ entry }, i) => !sources.slice(0, i).some(s =>
    s.entry.article === entry.article && s.entry.excerpt === entry.excerpt));
  return <div className="review-evidence">
    {parts.map(({ entry, label }) => <section key={label}>
      <div className="between">
        <b>{parts.length > 1 && label + " · "}Source passage</b>
        <button type="button" className="text-action" aria-haspopup="dialog" onClick={() =>
          open({ day: entry.date, id: entry.article, answer: entry.answer, excerpt: entry.excerpt })}>
          <BookOpen />Open in News{parts.length > 1 && <span className="sr-only"> · {label}</span>}
        </button>
      </div>
      <blockquote><Passage text={entry.excerpt} answer={entry.answer} /></blockquote>
      <small>Adapted from <External href={entry.url}>{boot.library.credit.author}</External>
        {" · "}<External href={boot.library.credit.license}>CC BY 4.0</External></small>
    </section>)}
  </div>;
}

function Prompt({ record, pair }: { record: Example; pair: boolean }) {
  const { entry, sources } = record;
  const [revealed, reveal] = useState(false);
  const paper = useRef<HTMLElement>(null);
  useLayoutEffect(() => {
    const node = paper.current;
    const reviews = node?.querySelector(".review-columns");
    const sheet = node?.closest(".sheet-body");
    if (revealed && node && reviews && sheet && reviews.getBoundingClientRect().bottom > sheet.getBoundingClientRect().bottom) {
      node.previousElementSibling?.scrollIntoView({ block: "start", behavior: "instant" });
    }
  }, [revealed]);
  return <article className="wording-prompt" ref={paper}>
    <div className="wording-paper">
      <div className="between" aria-live="polite" aria-atomic>
        <span>{when(entry.date)} · {entry.letters} letters{!pair && " · Item " + entry.item}</span>
        {revealed && <TopicName topic={entry.topic} />}
      </div>
      <div className="wording-text" aria-live="polite" aria-atomic>
        {pair ? sources.map((s, i) => <div className="wording-pair" key={s.label}>
          <span>{s.label}</span>
          <p>{i ? <Revision text={s.entry.clue} before={sources[0].entry.clue} /> : s.entry.clue}</p>
        </div>) : <p>{entry.clue}</p>}
      </div>
      <div className="between">
        <div className="wording-letters" aria-live="polite" aria-atomic>
          <span className="sr-only">{revealed ? "Answer " + entry.answer : "Answer hidden"}</span>
          {Array.from({ length: entry.letters }, (_, i) => <b key={i} aria-hidden="true">{revealed && entry.answer[i]}</b>)}
        </div>
        <button className={revealed ? "secondary" : "primary"} type="button" aria-expanded={revealed}
          onClick={() => reveal(!revealed)}>{revealed ? <><EyeOff />Hide answer and notes</> : <><Eye />Reveal answer and notes</>}</button>
      </div>
    </div>
    {revealed && <>
      <div className={"review-columns" + (pair ? " compare" : "")}>
        {pair ? sources.map(s => <Notes key={s.label} entry={s.entry} label={s.label + " " + s.entry.id} />) :
          <Notes entry={entry} label={sources.map(s => s.label + " " + s.entry.id).join(" · ")} />}
      </div>
      <StoryCredit sources={sources} />
    </>}
  </article>;
}

function Browse({ rows, pair }: { rows: Example[]; pair: boolean }) {
  const [filter, set] = useState("all");
  const [index, choose] = useState(0);
  const options = (pair ? editFilters : readFilters).map(([id, label, match]) =>
    ({ id, label, records: rows.filter(match) })).filter(option => option.records.length);
  const matches = options.find(o => o.id === filter)?.records ?? rows;
  const record = matches[index];
  return <>
    <div className="wording-controls">
      <Select aria-label="Filter wording examples" value={filter} onChange={e => { set(e.target.value); choose(0); }}>
        <option value="all">All {pair ? "pairs" : "clues"} · {rows.length}</option>
        {options.map(({ id, label, records }) => <option key={id} value={id}>{label} · {records.length}</option>)}
      </Select>
      <IconButton label="Previous clue" icon={ChevronLeft} disabled={!index} onClick={() => choose(index - 1)} />
      <Slider label="Wording entry" min={1} max={matches.length} value={index + 1}
        valueText={`${index + 1} of ${matches.length}, ${when(record.entry.date)}`} onChange={v => choose(v - 1)} />
      <IconButton label="Next clue" icon={ChevronRight} disabled={index === matches.length - 1} onClick={() => choose(index + 1)} />
      <strong>{index + 1} / {matches.length}</strong>
    </div>
    <Prompt key={filter + index} record={record} pair={pair} />
  </>;
}

function PracticeCounts({ report }: { report: WordingReport }) {
  const sheets = [report.original, report.revision];
  const totals = sheets.map((sheet, i) => {
    const other = new Map(sheets[1 - i].map(entry => [dated(entry), entry]));
    return sheet.map(entry => {
      const match = other.get(dated(entry));
      return { group: !match ? 2 : match.clue === entry.clue ? 0 : 1, clear: clear(entry) };
    });
  });
  return <>
    <h4>Practice clues with no flags</h4>
    <table aria-label="Unflagged practice clues by answer match">
      <thead><tr><th>Matched by date and answer</th><th>Original</th><th>Revised</th></tr></thead>
      <tbody>{["Same wording", "New wording", "On one sheet only"].map((label, group) => <tr key={label}>
        <th>{label}</th>{totals.map((sheet, i) => {
          const subset = sheet.filter(row => row.group === group);
          return <td key={i}>{subset.filter(row => row.clear).length} / {subset.length}</td>;
        })}
      </tr>)}</tbody>
    </table>
    <p>Both versions used the same practice dates. Many answers changed, so only the new wording row compares different clues for the same dated answers.</p>
  </>;
}

function FlagCounts({ rows, practice }: { rows: Example[]; practice?: WordingReport }) {
  const one = rows.filter(r => concerns(r.entry) === 1).length;
  const different = rows.filter(r => differs(r.entry)).length;
  return <Disclosure title="First-read counts and method">
    <p>Two AI sessions saw only the item number, date, answer length and clue. The answer, article and crossings were hidden.
      {practice && " Each shared prompt was reviewed once per session and counted on both practice sheets."}</p>
    <p>The two reviews disagreed on {different} of {rows.length} distinct {practice ? "practice" : "final"} clues.
      {" "}On {one}, only one review raised a flag. On {different - one}, both flagged the clue for different reasons.</p>
    <table aria-label="Flags on distinct clues">
      <thead><tr><th>Review</th><th>R</th><th>S</th><th>RS</th><th>Any flag</th><th>No flag</th></tr></thead>
      <tbody>{reviewers.map(id => {
        const marks = rows.map(r => r.entry[id].flag);
        const any = marks.filter(f => f !== "-").length;
        return <tr key={id}><th>AI {id}</th><td>{marks.filter(f => f.includes("R")).length}</td>
          <td>{marks.filter(f => f.includes("S")).length}</td><td>{marks.filter(f => f === "RS").length}</td>
          <td>{any}</td><td>{marks.length - any}</td></tr>;
      })}</tbody>
    </table>
    <p>R covers wording, grammar or capitalization. S marks insufficient specificity. RS counts under both and once under Any flag.
      A dash means no flag.</p>
    <p>A flagged clue may be difficult, ambiguous or both. Crossing letters can resolve some ambiguities.
      The reviews never affected puzzle choices, scores or learning.</p>
    {practice && <PracticeCounts report={practice} />}
  </Disclosure>;
}

export function Wording({ data }: { data: WordingReport }) {
  const original = data.original.map(entry => ({ entry, label: "Original" }));
  const revised = data.revision.map(entry => ({ entry, label: "Revised" }));
  const previous = new Map(original.map(s => [dated(s.entry), s]));
  const edits = revised.flatMap(s => {
    const before = previous.get(dated(s.entry));
    return before && before.entry.clue !== s.entry.clue ? [{ entry: s.entry, sources: [before, s] }] : [];
  });
  const practice = firstReads([...original, ...revised]).sort((a, b) => a.entry.item - b.entry.item);
  const finals = firstReads((data.finals ?? []).map(entry => ({ entry, label: "Final" })));
  const modes = [
    { key: "finals", label: "Finals", rows: finals }, { key: "edits", label: "Practice edits", rows: edits },
    { key: "practice", label: "Practice first reads", rows: practice },
  ] as const;
  const [view, select] = useState<View>(finals.length ? "finals" : edits.length ? "edits" : "practice");
  const active = modes.find(m => m.key === view)!;
  if (!active.rows.length) return <Empty icon={BookOpen}>No saved wording reviews are available.</Empty>;
  return <section className="wording">
    <div className="between"><h3>How did the clues read?</h3>
      <a className="text-action" href="/api/results/wording.json" download><Download />Marks JSON</a></div>
    <p className="quiet">Two saved AI reviews. Each saw the date, answer length and clue. No live model or human ratings.
      These marks never affected scores or learning.</p>
    <div className="wording-views" role="group" aria-label="Wording collection">
      {modes.filter(m => m.rows.length).map(m => <button key={m.key} type="button" aria-pressed={view === m.key}
        onClick={() => select(m.key)}>{m.label} <span>{m.rows.length}</span></button>)}
    </div>
    {view === "edits" ? <Comparison {...data} edits={edits} /> : <FirstReadSummary rows={active.rows} final={view === "finals"} />}
    <Browse key={"browse-" + view} rows={active.rows} pair={view === "edits"} />
    <FlagCounts key={view === "finals" ? "final" : "practice"} rows={view === "finals" ? finals : practice}
      practice={view === "finals" ? undefined : data} />
  </section>;
}
