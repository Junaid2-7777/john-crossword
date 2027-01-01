import { ArrowUp, BookOpen, ChevronDown, List, Newspaper, Search, X } from "lucide-react";
import { useMemo, useRef, useState, type ReactNode } from "react";
import { n, PERSON, useApp, useData } from "@/lib/local";
import { PEOPLE, type BlankSlot, type Person } from "@/lib/model";
import { longId } from "./board";
import { Disclosure, Fingerprint, IconButton, Pager, ReaderIcon, Remote } from "./ui";

type Text = { title: string; body?: string };
export type Reading = { reading: Text[]; view_hash: string };
const limit = 6;

const fold = (s: string) => s.normalize("NFD").replace(/\p{M}/gu, "").toLowerCase();
const tokens = (s: string) => fold(s).match(/[\p{L}\p{N}]+/gu) ?? [];

function highlight(s: string, terms: string[]) {
  if (!terms.length) return s;
  return s.split(/([\p{L}\p{N}\p{M}]+)/u).map((part, i) => {
    if (i % 2 === 0) return part;
    const word = fold(part);
    return terms.some(t => word.includes(t)) ? <mark key={i}>{part}</mark> : part;
  });
}

function Story({ story, terms }: { story: Text; terms: string[] }) {
  const { title, body } = story;
  const heading = highlight(title, terms);
  if (!body) return <div className="news-title">
    <span>{heading}</span><small>Headline only</small>
  </div>;
  const direct = fold(title);
  const extra = terms.find(t => !direct.includes(t));
  const match = extra ? body.split(/(?<=[.!?])\s+|\n+/u).find(s => fold(s).includes(extra)) : null;
  return <details className="news-body">
    <summary>
      <span className="news-title"><span>{heading}</span><small>Full text<ChevronDown /></small></span>
      {match && <span className="news-extract">{highlight(match, terms)}</span>}
    </summary>
    <p>{highlight(body, terms)}</p>
  </details>;
}

function ListOfStories({ data, query, fullOnly, offset, turn, person }: {
  data: Reading; query: string; fullOnly: boolean; offset: number; turn: (n: number) => void; person: Person;
}) {
  const { boot } = useApp();
  const index = useMemo(() => data.reading.map(story => ({
    story, value: fold(story.title + "\n" + (story.body ?? "")),
  })), [data]);
  const terms = [...new Set(tokens(query))];
  const items = index.filter(item =>
    (!fullOnly || item.story.body) && terms.every(t => item.value.includes(t)));
  const full = data.reading.filter(story => story.body).length;
  return <>
    <div className="reading-total">
      <span role="status">{query || fullOnly ? `${n(items.length)} ${items.length === 1 ? "match" : "matches"}` :
        `${n(data.reading.length)} headlines · ${n(full)} full articles`}</span>
      <Pager total={items.length} offset={offset} limit={limit} onChange={turn} />
    </div>
    <div className="reading-list" key={JSON.stringify([person, query, fullOnly, offset])}>
      {items.length ? items.slice(offset, offset + limit).map(({ story }, i) =>
        <Story key={i} story={story} terms={terms} />)
        : <p>No match in this reader’s news. Try fewer words.</p>}
    </div>
    <Disclosure title="What can this reader see?">
      <p>The {PERSON[person].name.toLowerCase()} gets {n(data.reading.length)} headlines and {n(full)} complete articles.
        {" "}Full access covers {PERSON[person].reads.toLowerCase()}. Each search uses only visible text.</p>
      <p>The engine checks these articles and the blank board against the original reader’s input.
        This reader stops after {boot.rules.limits[person]} consecutive misses.</p>
      <Fingerprint text={data.view_hash} label="Reader input" />
    </Disclosure>
  </>;
}

export function PlayTools({ children, url, word, returnToBoard, fixedReader }: {
  children: ReactNode; url: string; word: BlankSlot; returnToBoard: () => void; fixedReader?: Person;
}) {
  const [open, setOpen] = useState(false);
  const [selected, choose] = useState<Person>("sports_fan");
  const person = fixedReader ?? selected;
  const [fullOnly, restrict] = useState(false);
  const [query, search] = useState("");
  const [start, turn] = useState(0);
  const input = useRef<HTMLInputElement>(null);
  const panel = useRef<HTMLDivElement>(null);
  const result = useData<Reading>(open ? `${url}/reading?reader=${person}` : null);
  const change = (next: string) => { search(next); turn(0); };
  return <div className="play-tools" ref={panel}>
    <div className="segment" role="group" aria-label="Puzzle resources">
      <button type="button" aria-pressed={!open} onClick={() => setOpen(false)}><List />Clues</button>
      <button type="button" aria-pressed={open} onClick={() => {
        setOpen(true);
        if (window.matchMedia("(max-width: 780px)").matches)
          requestAnimationFrame(() => panel.current?.scrollIntoView({ block: "start" }));
      }}><Newspaper />Reader’s news</button>
    </div>
    {!open ? children :
      <section className="play-reading" aria-label="Reader’s news">
        <button className="back-to-grid" type="button" onClick={returnToBoard}>
          <span><b>{longId(word.id)}</b> {word.clue} ({word.length})</span>
          <ArrowUp /><span className="sr-only">Return to grid</span>
        </button>
        {fixedReader ? <h2 className="fixed-reader"><ReaderIcon who={person} />{PERSON[person].name}</h2> :
        <div className="reading-tabs" role="group" aria-label="Read as">
          {PEOPLE.map(who => <button key={who} type="button" className={who} aria-pressed={person === who}
            onClick={() => { choose(who); turn(0); }}><ReaderIcon who={who} />{PERSON[who].label}</button>)}
        </div>}
        <div className="reading-search">
          <div className="search">
            <Search aria-hidden="true" />
            <input type="search" aria-label="Search reader’s news" placeholder="Search reader’s news"
              autoComplete="off" spellCheck={false} maxLength={120} ref={input} value={query} onChange={e => change(e.target.value)} />
            {query && <IconButton icon={X} label="Clear search" onClick={() => { change(""); input.current?.focus(); }} />}
          </div>
          <button className="small-button" type="button" aria-pressed={fullOnly} onClick={() => {
            restrict(!fullOnly); turn(0);
          }}><BookOpen />Full text only</button>
        </div>
        <Remote value={result} pending="Checking reader input…">{data =>
          <ListOfStories data={data} query={query} fullOnly={fullOnly} offset={start} turn={turn} person={person} />
        }</Remote>
      </section>}
  </div>;
}
