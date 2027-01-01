import { BookOpen, Check, ChevronLeft, ChevronRight, Equal, Minus, Plus } from "lucide-react";
import { n, pct, PERSON, useApp } from "@/lib/local";
import type { Person, Span } from "@/lib/model";
import { Slider } from "./range";
import { Disclosure, IconButton } from "./ui";

type Match = {
  word: string; score: number; rank: number; conflicts: number[];
  contributions: { coverage: number; proximity: number; headline: number; capital: number };
  shared: string[]; nearby: string[]; excerpt: string; field: Span["field"]; title: string;
  sources: { id: string; span: Span }[];
};
export type MatchExplanation = {
  day: string; reader: Person; slot: string; pattern: string; view_hash: string;
  units: number; terms: { term: string; frequency: number; weight: number }[];
  ranked: number; compatible: number; candidates: Match[]; excluded: Match[];
};
type RankingProps = {
  data: MatchExplanation; clueArticle: string; selected: number; choose: (i: number) => void;
};

function Crossings({ data, selected, choose }: Omit<RankingProps, "clueArticle">) {
  const { candidates, excluded, ranked, compatible, pattern } = data;
  if (!ranked) return <p>No words of this length matched the clue in this reader’s news.</p>;
  const lead = candidates[0];
  const higher = lead && lead.rank - 1;
  return <div className="match-crossings">
    <p><b>{n(compatible)} of {n(ranked)}</b> words fit <b className="spelled">{pattern.replaceAll(".", "·")}</b>.
      {!!higher && <> <b>{higher === 1 && excluded[0] ? excluded[0].word : n(higher) + " words"}</b> ranked ahead of {lead.word}.</>}</p>
    {!!excluded.length && <div className="match-removed" role="group" aria-label="Top words excluded by crossings">
      <span>Ruled out by crossings</span>
      {excluded.map((item, i) => {
        const index = i + candidates.length;
        return <button key={item.word} type="button" onClick={() => choose(index)} aria-pressed={selected === index}>
          <s>{item.word}</s> <span>{item.score.toFixed(3)}</span>
          <span className="sr-only">Excluded by crossings, rank {item.rank} before crossings</span>
        </button>;
      })}
    </div>}
  </div>;
}

function MatchedText({ item, day, clueArticle }: { item: Match; day: string; clueArticle: string }) {
  const { open } = useApp();
  const { word, sources, excerpt, shared, field } = item;
  const fieldLabel = field === "title" ? "Headline" : "Sentence";
  const several = sources.length > 1;
  // The score uses the whole unit. A term or even the word can fall outside the visible excerpt.
  const parts = excerpt.split(/([\p{L}\p{N}_]+)/u);
  return <div className="match-passage">
    <div className="between">
      <strong>{fieldLabel}{!several && sources.length === 1 && (sources[0].id === clueArticle
        ? " · Same article as the clue" : " · Different article from the clue")}</strong>
      {!several && sources.length === 1 && <button type="button" className="text-action" aria-haspopup="dialog"
        onClick={() => open({ day, id: sources[0].id, span: sources[0].span, answer: word })}>
        <BookOpen />Open match in News
      </button>}
    </div>
    <blockquote>{parts.map((part, i) => {
      if (part.toUpperCase() === word) return <mark key={i}>{part}</mark>;
      if (shared.includes(part.toLowerCase())) return <b key={i}>{part}</b>;
      return part;
    })}</blockquote>
    {field === "body" && <p className="quiet">{item.title}</p>}
    {Array.from(excerpt).length >= 144 && <p className="quiet">The reader scored the full {fieldLabel.toLowerCase()}. This excerpt shows 144 characters.</p>}
    {several && <>
      <p>{n(sources.length)} passages match. The original occurrence is uncertain.</p>
      <div className="button-row">{sources.map((source, i) => <button key={i} type="button"
        className="text-action" aria-haspopup="dialog"
        onClick={() => open({ day, id: source.id, span: source.span, answer: word })}>
        <BookOpen />Match {i + 1} in News · {source.id === clueArticle ? "clue article" : "different article"}
      </button>)}</div>
    </>}
  </div>;
}

const parts = [
  ["coverage", "Coverage"], ["proximity", "Nearby"], ["headline", "Headline"], ["capital", "Capitalized"],
] as const;
function Breakdown({ item }: { item: Match }) {
  return <dl className="match-equation" aria-label={"Score breakdown for " + item.word}>
    {parts.map(([key, label], i) => <div key={key}>
      <dt>{i > 0 && <Plus aria-hidden="true" />}{label}</dt><dd>{item.contributions[key].toFixed(6)}</dd>
    </div>)}
    <div><dt><Equal aria-hidden="true" />Match score</dt><dd>{item.score.toFixed(6)}</dd></div>
  </dl>;
}

function Flag({ yes }: { yes: boolean }) {
  return <td><span className="sr-only">{yes ? "Yes" : "No"}</span>
    {yes ? <Check className="right" aria-hidden="true" /> : <Minus aria-hidden="true" />}</td>;
}

function Terms({ data, item }: { data: MatchExplanation; item?: Match }) {
  const terms = [...data.terms].sort((a, b) => b.weight - a.weight);
  const largest = terms[0]?.weight || 1;
  const gap = terms.find(({ term }) => /^_+$/.test(term));
  return <div className="match-terms">
    <div className="between"><h4>Clue terms</h4>
      {item && <span>{item.shared.length} shared · {item.nearby.length} within three words</span>}
    </div>
    <p>Rarer terms weigh more across {n(data.units)} headlines and sentences.</p>
    {terms.length > 0 && <table aria-label="Clue term weights">
      <thead><tr><th>Term</th><th>Count</th><th>Weight</th>{item && <><th>Shared</th><th>Nearby</th></>}</tr></thead>
      <tbody>{terms.map(({ term, frequency, weight }) => {
        const shared = !!item?.shared.includes(term);
        return <tr key={term} className={shared ? "matched" : ""}>
          <th scope="row">{term}</th><td>{n(frequency)}</td>
          <td><div className="term-weight"><span aria-hidden="true"><i style={{ width: pct(weight / largest, 3) }} /></span>
            <span title={String(weight)}>{weight.toFixed(3)}</span></div></td>
          {item && <><Flag yes={shared} /><Flag yes={item.nearby.includes(term)} /></>}
        </tr>;
      })}</tbody>
    </table>}
    {gap && <p>The reader counts the blank <code>{gap.term}</code> as a term, so it carries weight too.</p>}
    <Disclosure title="How the reader scored each word">
      <p>Each word kept its strongest match in a single headline or sentence.</p>
      <p>Coverage gives up to 0.60 for the share of clue weight found in the text. Nearby adds up to 0.25
        for the share within three words of the candidate. A headline adds 0.05 and a capitalized word adds 0.10.</p>
      <p>Scores rank text matches. The creator estimates hit probabilities separately. Figures are rounded for display.</p>
      <p>Confirmed letters eliminate words before the reader compares scores. The bars show the saved shortlist.
        Up to three of the highest-ranked exclusions appear below it. Inspecting a word leaves the saved play unchanged.</p>
    </Disclosure>
  </div>;
}

export function Ranking({ data, clueArticle, selected, choose }: RankingProps) {
  const items = [...data.candidates, ...data.excluded];
  const item = items[selected];
  return <div className="match-details">
    <Crossings data={data} selected={selected} choose={choose} />
    {item && <>
      <div className="match-selector">
        <h4 aria-live="polite" aria-atomic="true">{item.word} <span>Rank {n(item.rank)} before crossings</span></h4>
        {items.length > 1 && <>
          <IconButton label="Previous match" icon={ChevronLeft} disabled={!selected} onClick={() => choose(selected - 1)} />
          <Slider label="Inspect a match" min={1} max={items.length} value={selected + 1}
            valueText={[item.word, (selected + 1) + " of " + items.length, item.conflicts.length ? "Excluded" : "Fits"].join(", ")}
            onChange={v => choose(v - 1)} />
          <IconButton label="Next match" icon={ChevronRight} disabled={selected === items.length - 1} onClick={() => choose(selected + 1)} />
          <span>{selected + 1} / {items.length}</span>
        </>}
      </div>
      {item.conflicts.length > 0 && <p className="match-conflict" role="status"><strong>Excluded.</strong>{" "}
        {item.conflicts.map(i => "Position " + i + " needs " + data.pattern[i - 1] + ", got " + item.word[i - 1]).join(" · ")}.
      </p>}
      <MatchedText item={item} day={data.day} clueArticle={clueArticle} />
      <p className="match-access quiet">Full text for {PERSON[data.reader].label.toLowerCase()} · Headlines only for other topics</p>
      <Breakdown item={item} />
    </>}
    <Terms data={data} item={item} />
  </div>;
}
