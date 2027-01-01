import {
  ArrowDown, BookOpen, Check, ChevronRight, CircleX, FileDown, FileText, LibraryBig, ListFilter,
  Newspaper, Search, SearchX, TextSearch,
} from "lucide-react";
import { useEffect, useRef, useState } from "react";
import type { Candidate, Day, NewsRow, Page, RunDetail, SourceRef, Span, Story, Topic } from "@/lib/model";
import { TOPICS } from "@/lib/model";
import { go, human, KIND, n, PERSON, runDate, stamp, TOPIC, useApp, useData, when } from "@/lib/local";
import { Disclosure, Drawer, Empty, External, Fingerprint, IconButton, Pager, Problem, Remote, Select, TopicName } from "./ui";
import { Passage } from "./inspect";
import { EditionVolume } from "./edition-volume";
import { AnswerItem, LibraryResults, MatchesByDate, PAGE_SIZE, ReportItem, type LibraryPage } from "./library-search";

function Highlight({ text, span, answer }: { text: string; span?: Span; answer?: string }) {
  if (!span) return text;
  // Python stores Unicode code-point offsets. JavaScript slice normally counts UTF-16 units.
  const chars = Array.from(text);
  const inside = chars.slice(span.start, span.end).join("");
  return <>{chars.slice(0, span.start).join("")}<span className="source-range" data-source-range>
    {answer ? <Passage text={inside} answer={answer} /> : inside}
  </span>{chars.slice(span.end).join("")}</>;
}
function hostname(link: string) {
  try { return new URL(link).hostname.replace(/^www\./, ""); }
  catch { return link; }
}

// Earlier wording reviews store the verbatim passage without numerical offsets.
function excerptRange(article: Story["article"], text?: string): Span | undefined {
  if (!text) return;
  for (const field of ["title", "body"] as const) {
    const at = article[field].indexOf(text);
    if (at < 0) continue;
    const start = Array.from(article[field].slice(0, at)).length;
    return { field, start, end: start + Array.from(text).length };
  }
}

function ArticleText({ data, source }: { data: Story; source: SourceRef }) {
  const { article, credit, candidates, full_access } = data;
  const [focus, set] = useState(() => ({ span: source.span ?? excerptRange(article, source.excerpt), answer: source.answer }));
  const main = useRef<HTMLDivElement>(null);
  function locate() {
    const range = main.current?.querySelector<HTMLElement>("[data-source-range]");
    range?.scrollIntoView({ block: "center", behavior: "instant" });
  }
  useEffect(() => { if (focus.span) locate(); }, [focus]);
  const full = full_access[0];
  return <div className="reading article" ref={main}>
    <div className="between"><TopicName topic={article.topic} /><span className="quiet">{stamp(article.published_at)}</span></div>
    <h3><Highlight text={article.title} answer={focus.answer} span={focus.span?.field === "title" ? focus.span : undefined} /></h3>
    <div className="source-by"><External href={article.url}>{credit.author}</External> · {article.section}
      {" · "}<External href={credit.license}>CC BY 4.0</External></div>
    <div className="access">
      <BookOpen />
      <span>{full ? `${PERSON[full].name} read the full article. The other two saw its headline.` : "All three readers saw only the headline."}</span>
    </div>
    {focus.span && <button className="text-action" type="button" onClick={locate}>
      <ArrowDown />Find {focus.answer || "the match"} in the {focus.span.field === "title" ? "headline" : "text"}
    </button>}
    <div className="article-body">
      <Highlight text={article.body} answer={focus.answer} span={focus.span?.field === "body" ? focus.span : undefined} />
    </div>
    {candidates.length > 0 && <Disclosure title={`Clue candidates (${candidates.length})`} open>
      {candidates.map(c => <div className="variant" key={c.answer}>
        <strong>{c.answer}</strong>
        {c.variants.map((v, index) => <button className="variant-item" key={index}
          onClick={() => set({ span: v.evidence, answer: c.answer })}>
          <span>{v.clue}<small>{human(v.rule)} · {v.cue}{v.partial && " · partial headline hint"}</small></span><TextSearch />
        </button>)}
      </div>)}
    </Disclosure>}
    <Disclosure title={`Publisher references (${article.citations.length})`}>
      <ol className="references">{article.citations.map((link, i) => <li key={i}><External href={link}>{hostname(link)}</External></li>)}</ol>
      <p className="quiet">These are the publisher’s links. The reader never follows them during play.</p>
    </Disclosure>
    <Disclosure title="Attribution and processing">
      <p>{credit.changes}</p>
      <p>Published {stamp(article.published_at)}. Updated {stamp(article.updated_at)}.</p>
      {!!article.signals.length && <p>Topic signals include {article.signals.join(", ")}.</p>}
      <Fingerprint label="Text" text={article.text_hash} />
      <External href={credit.scope}>Publisher reuse terms</External>
    </Disclosure>
  </div>;
}
export function Article({ source, close }: { source: SourceRef; close: () => void }) {
  const value = useData<Story>(`/api/news/${source.day}/${source.id}`);
  return <Drawer title={`Article · ${when(source.day)}`} close={close} wide>
    <Remote value={value}>{data => <ArticleText data={data} source={source} />}</Remote>
  </Drawer>;
}
function EditionInfo({ edition }: { edition: Day }) {
  const { boot } = useApp();
  const stats = edition.bank;
  return <Disclosure title="How this edition was built">
    <div className="data-stages">
      <div><Newspaper /><b>{n(edition.index_count)}</b>indexed stories</div>
      <div><FileText /><b>{n(edition.articles)}</b>articles retained</div>
      <div><TextSearch /><b>{n(stats.answers)}</b>possible answers</div>
      <div><LibraryBig /><b>{n(stats.variants)}</b>clue options</div>
    </div>
    <p>{n(edition.words)} body words and {n(edition.references)} publisher references. {n(stats.stories)} stories support at least one answer. {n(stats.paired)} answers have two clue options.</p>
    <h4>Excluded from this edition</h4>
    <div className="simple-list">{Object.entries(edition.excluded).map(([key, v]) =>
      <div key={key}><span>{human(key)}</span><strong>{n(v)}</strong></div>)}</div>
    <h4>Clues by writing rule</h4>
    <div className="simple-list">{Object.entries(stats.rules).sort((a,b) => b[1] - a[1]).map(([key, v]) =>
      <div key={key}><span>{human(key)}</span><strong>{n(v)}</strong></div>)}</div>
    <p className="quiet">Publisher index captured {stamp(edition.retrieved_at)}. {boot.library.credit.changes}</p>
    <Fingerprint label="Edition" text={edition.digest} />
    <Fingerprint label="Language analysis" text={edition.analysis_digest} />
    <Fingerprint label="Clue bank" text={edition.bank_digest} />
  </Disclosure>;
}
function Candidates({ edition, search, topic, ids }: { edition: Day; search: string; topic: string; ids?: string[] }) {
  const value = useData<{ candidates: Candidate[] }>(`/api/bank/${edition.date}`);
  const [offset, change] = useState(0);
  const term = search.trim().toLowerCase();
  return <Remote value={value}>{data => {
    const choices = data.candidates.filter(c => (!ids || ids.includes(c.article_id)) &&
      (topic === "all" || c.topic === topic) &&
      (!term || c.answer.toLowerCase().includes(term) || c.variants.some(v => v.clue.toLowerCase().includes(term))));
    if (!choices.length) return <Empty icon={SearchX}>No matching answers. Try a shorter search or another topic.</Empty>;
    return <>
      <div className="between"><h3>{n(choices.length)} possible answers</h3></div>
      <div className="story-list">
        {choices.slice(offset, offset + PAGE_SIZE).map(c => <AnswerItem key={c.answer} day={edition.date} item={c} />)}
      </div>
      <Pager total={choices.length} offset={offset} limit={PAGE_SIZE} onChange={change} />
    </>;
  }}</Remote>;
}
function Reports({ day, term, topic, filter, reset }: {
  day: string; term: string; topic: string; filter?: string; reset: () => void;
}) {
  const [offset, jump] = useState(0);
  const query = new URLSearchParams({ topic, q: term, run: filter || "", offset: String(offset), limit: String(PAGE_SIZE) });
  const value = useData<Page<NewsRow>>(`/api/news/${day}?${query}`);
  return <Remote value={value}>{page => page.total ? <>
    <div className="between"><h3>{n(page.total)} {page.total === 1 ? "article" : "articles"}</h3><span className="quiet">Newest first</span></div>
    <div className="story-list">
      {page.items.map(item => <ReportItem key={item.id} day={day} item={item} />)}
    </div>
    <Pager limit={PAGE_SIZE} offset={offset} total={page.total} onChange={v => {
      jump(v); document.querySelector(".news-search")?.scrollIntoView({ block: "start" });
    }} />
  </> : <Empty icon={SearchX} action={<button className="small-button" onClick={reset}>Clear filters</button>}>No articles match this search.</Empty>}</Remote>;
}

export function News() {
  const { boot, run, mark, day } = useApp();
  const { editions, totals, answers } = boot.library;
  const data = useData<RunDetail>(run ? `/api/runs/${run.id}` : null, run?.status);
  const selectedDate = day || runDate(run, mark.position);
  const selected = editions.find(e => e.date === selectedDate) || editions[0];
  const edition = selected.date;
  const [tab, setTab] = useState<"reports" | "words">("reports");
  const [scope, setScope] = useState(Boolean(day));
  const [allDates, setAllDates] = useState(false);
  const [libraryScope, setLibraryScope] = useState(false);
  const [offset, jump] = useState(0);
  const [search, type] = useState("");
  const [topic, pick] = useState<Topic | "all">("all");
  const [term, setTerm] = useState("");
  const heading = useRef<HTMLHeadingElement>(null);
  const input = useRef<HTMLInputElement>(null);
  const targetDate = useRef<string | null>(null);
  const results = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (search.trim() === term) return;
    const timer = setTimeout(() => { setTerm(search.trim()); jump(0); }, 200);
    return () => clearTimeout(timer);
  }, [search, term]);
  useEffect(() => {
    if (!allDates && targetDate.current === edition) {
      targetDate.current = null;
      heading.current?.focus();
      heading.current?.scrollIntoView({ block: "nearest" });
    }
  }, [edition, allDates]);
  function clear() { pick("all"); type(""); setTerm(""); jump(0); }
  function reset() { clear(); input.current?.focus(); }
  const manifest = data.data?.manifests?.[edition];
  const runDays = Object.keys(data.data?.manifests ?? {}).length;
  const canScope = allDates ? runDays > 0 : !!manifest;
  const usingRun = canScope && (allDates ? libraryScope : scope);
  const query = new URLSearchParams({ mode: tab, topic, q: term, run: usingRun && run ? run.id : "",
    offset: String(offset), limit: String(PAGE_SIZE) });
  const matches = useData<LibraryPage>(allDates ? `/api/news/search?${query}` : null);
  const counts = allDates ? matches.data?.counts : usingRun && manifest ? manifest.counts : selected.counts;
  const key = [edition, term, topic, usingRun, tab].join("|");
  function changeMode(mode: typeof tab) {
    setTab(mode);
    jump(0);
    if (!allDates) clear();
    else if (mode === "words" && topic === "other") pick("all");
  }
  function toggleScope() {
    if (allDates) { setLibraryScope(!libraryScope); jump(0); }
    else { setScope(!scope); clear(); }
  }
  function select(d: string) {
    if (allDates) {
      targetDate.current = d;
      setAllDates(false);
      setScope(usingRun);
      if (!matches.data?.dates[d]) clear();
    } else if (d !== edition) clear();
    if (d !== edition) go("news", mark, d);
  }
  return <>
    <div className="section-head"><h1>News library</h1>
      <span className="quiet library-totals">{n(totals.articles)} articles · {n(totals.words)} words · {n(answers)} daily answers
        <a className="icon-button" href="/api/news/datasets.json" download
          title="Download library metadata (JSON)" aria-label="Download library metadata (JSON)"><FileDown aria-hidden /></a>
      </span>
    </div>
    <div className="split-view">
      <aside className="run-list editions">
        {allDates ? <MatchesByDate dates={matches.data?.dates} select={select} /> : <>
          <div className="between"><h2>Editions <span>{editions.length}</span></h2></div>
          <EditionVolume editions={editions} selected={selected} select={select} />
          <Select className="mobile-dates" aria-label="Edition" value={edition} onChange={e => select(e.target.value)}>
            {editions.map(e => <option key={e.date} value={e.date}>{when(e.date)} · {n(e.articles)} articles</option>)}
          </Select>
          <div className="edition-list">{[...editions].reverse().map(e => <button key={e.date} type="button" onClick={() => select(e.date)}
            className="edition" aria-pressed={edition === e.date}>
            <span><b>{when(e.date)}</b><small>{e.group === "extra" ? "Additional" : KIND[e.group]}</small></span>
            <span>{n(e.articles)}<ChevronRight /></span>
          </button>)}</div>
        </>}
      </aside>
      <div className="library-detail">
        <div className="between">
          <h2 ref={heading} tabIndex={-1}>{allDates ? usingRun ? "Run editions" : "All editions" : when(edition, "long")}</h2>
          <div className="segment">
            <button aria-pressed={tab === "reports"} onClick={() => changeMode("reports")}><Newspaper />News</button>
            <button aria-pressed={tab === "words"} onClick={() => changeMode("words")}><TextSearch />Clues</button>
          </div>
        </div>
        {allDates ? <div className="quiet">{usingRun ?
          "Dates outside the selected run are hidden." :
          "Search every saved edition or select a date to browse it."}</div> : <>
          <div className="quiet">AllIndia.news · {n(selected.words)} body words · {n(selected.bank.variants)} clue options</div>
          <EditionInfo edition={selected} />
        </>}
        {canScope && <button type="button" className="scope" aria-pressed={usingRun} onClick={toggleScope}>
          <span className="check-box">{usingRun && <Check />}</span>Only articles from the selected run
          <b>{allDates ? `${n(runDays)} ${runDays === 1 ? "date" : "dates"}` : `${manifest?.article_ids.length} / ${selected.articles}`}</b>
        </button>}
        {data.error && <Problem retry={data.retry}>{data.error}</Problem>}
        <div className="news-search">
          <div className="edition-query">
            <label className="search"><Search /><input ref={input} type="search" maxLength={120} value={search}
              placeholder={tab === "reports" ? "Search titles and full text" : "Search answers and clues"}
              aria-label={tab === "reports" ? "Search articles" : "Search clues"} onChange={e => type(e.target.value)} />
              {search && <IconButton label="Clear search" icon={CircleX} onClick={() => {
                type(""); setTerm(""); jump(0); input.current?.focus();
              }} />}</label>
            <div className="segment" role="group" aria-label="Search dates">
              <button aria-pressed={!allDates} title={when(edition, "long")} onClick={() => setAllDates(false)}>This date</button>
              <button aria-pressed={allDates} onClick={() => { if (!allDates) { setAllDates(true); jump(0); } }}>All dates</button>
            </div>
          </div>
          <div className="filters"><ListFilter />
            <button className="small-button" aria-pressed={topic === "all"} onClick={() => { pick("all"); jump(0); }}>All topics</button>
            {TOPICS.filter(t => (allDates || counts?.[t] || topic === t) && (tab === "reports" || t !== "other")).map(t =>
              <button key={t} className="small-button" aria-pressed={topic === t} onClick={() => { pick(t); jump(0); }}>
                {TOPIC[t]}{counts && (allDates || tab === "reports") && <span>{n(counts[t] || 0)}</span>}</button>)}
          </div>
        </div>
        {allDates ? <div className="library-results" ref={results} tabIndex={-1}>
          <span className="sr-only" role="status">{matches.data &&
            `${n(matches.data.total)} ${tab === "reports" ? "article" : "answer"} matches`}</span>
          <Remote value={matches} pending="Searching the library…">{page =>
            <LibraryResults page={page} words={tab === "words"} term={term} select={select} reset={reset} jump={v => {
              jump(v); results.current?.focus({ preventScroll: true }); results.current?.scrollIntoView({ block: "start" });
            }} />}</Remote>
        </div> : tab === "reports" ?
          <Reports key={key} day={edition} term={term} topic={topic} filter={usingRun ? run?.id : undefined} reset={reset} /> :
          <Candidates key={key} edition={selected} search={term} topic={topic} ids={usingRun ? manifest?.article_ids : undefined} />}
      </div>
    </div>
  </>;
}
