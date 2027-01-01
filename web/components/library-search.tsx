import { ChevronRight, SearchX, TextSearch } from "lucide-react";
import { Fragment } from "react";
import { human, n, pct, stamp, useApp, when } from "@/lib/local";
import type { Candidate, NewsRow, Page, Span, Topic } from "@/lib/model";
import { Empty, Pager, TopicName } from "./ui";

export const PAGE_SIZE = 15;
type ArticleHit = NewsRow & { match?: Span; snippet?: string };
export type LibraryPage = Page<(ArticleHit | Candidate) & { date: string }> & {
  counts: Record<Topic, number>;
  dates: Record<string, number>;
};

function Match({ text, term }: { text: string; term?: string }) {
  if (!term) return text;
  const literal = term.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  const hit = new RegExp(literal, "iu").exec(text);
  if (!hit) return text;
  return <>{text.slice(0, hit.index)}<mark>{hit[0]}</mark>{text.slice(hit.index + hit[0].length)}</>;
}

export function ReportItem({ day, item, term }: { day: string; item: ArticleHit; term?: string }) {
  const { open } = useApp();
  return <button className="story" onClick={() => open({ day, id: item.id, span: item.match })}>
    <span>
      <span className="story-meta"><TopicName topic={item.topic} />{stamp(item.published_at, true)}</span>
      <strong><Match text={item.title} term={term} /></strong>
      {item.snippet && <span className="story-snippet"><Match text={item.snippet} term={term} /></span>}
      <span className="story-meta">{n(item.word_count)} words · {n(item.references)} sources
        {!!item.candidates && <> · {n(item.candidates)} {item.candidates === 1 ? "answer" : "answers"}</>}</span>
    </span>
    <ChevronRight />
  </button>;
}

export function AnswerItem({ day, item, term }: { day: string; item: Candidate; term?: string }) {
  const { open } = useApp();
  return <div className="variant">
    <div className="between"><b><Match text={item.answer} term={term} /></b><TopicName topic={item.topic} /></div>
    {item.variants.map((v, i) => <button className="variant-item" key={i}
      onClick={() => open({ day, id: item.article_id, span: v.evidence, answer: item.answer })}>
      <span><Match text={v.clue} term={term} /><small>{human(v.rule)} · {human(v.cue)}{v.partial && " · partial headline hint"}</small></span>
      <TextSearch />
    </button>)}
  </div>;
}

export function MatchesByDate({ dates, select }: { dates?: LibraryPage["dates"]; select: (date: string) => void }) {
  const rows = Object.entries(dates ?? {}).sort(([a], [b]) => b.localeCompare(a));
  const peak = Math.max(1, ...rows.map(([, count]) => count));
  return <>
    <div className="between"><h2>Matches by date</h2>
      {dates && <span className="quiet">{rows.length} {rows.length === 1 ? "date" : "dates"}</span>}</div>
    <div className="match-dates" role="group" aria-label="Browse matches by date">
      {rows.map(([date, count]) => <button key={date} type="button" onClick={() => select(date)}>
        <time dateTime={date}>{when(date)}</time>
        <span aria-hidden="true"><i style={{ width: pct(count / peak, 4) }} /></span>
        <b>{n(count)}<span className="sr-only"> {count === 1 ? "match" : "matches"}</span></b>
        <ChevronRight />
      </button>)}
    </div>
  </>;
}

export function LibraryResults({ page, term, words, select, reset, jump }: {
  page: LibraryPage; term: string; words: boolean;
  select: (date: string) => void; reset: () => void; jump: (offset: number) => void;
}) {
  const unit = words ? "possible answer" : "article";
  if (!page.total) return <Empty icon={SearchX} action={<button className="small-button" onClick={reset}>Clear filters</button>}>
    No {unit}s match this search.
  </Empty>;
  return <>
    <div className="between"><h3>{n(page.total)} {unit}{page.total !== 1 && "s"}</h3>
      <span className="quiet">{words ? "By date and answer" : "Newest first"}</span></div>
    <div className="story-list library-matches">
      {page.items.map((item, i) => <Fragment key={item.date + ("answer" in item ? item.answer : item.id)}>
        {page.items[i - 1]?.date !== item.date && <button className="text-action result-date" onClick={() => select(item.date)}>
          <span className="sr-only">Browse </span><time dateTime={item.date}>{when(item.date, "long")}</time><ChevronRight />
        </button>}
        {"answer" in item ? <AnswerItem day={item.date} item={item} term={term} /> :
          <ReportItem day={item.date} item={item} term={term} />}
      </Fragment>)}
    </div>
    <Pager limit={PAGE_SIZE} offset={page.offset} total={page.total} onChange={jump} />
  </>;
}
