import {
  Activity, BookOpen, ChartNoAxesCombined, CircleHelp, ClipboardCheck, GraduationCap, History, Monitor,
  Newspaper, PencilLine, Play, Plus, ScanSearch, StepForward, UsersRound,
} from "lucide-react";
import { useEffect, useState, type ReactNode } from "react";
import { active, href, n, PERSON, post, request, runDate, useApp, useData, useLocation, Workspace, type Overlay } from "@/lib/local";
import { PEOPLE, type Action, type Boot, type Live, type Run, type RunSpec, type SourceRef, type View } from "@/lib/model";
import { Brand, Disclosure, Drawer, Fingerprint, IconButton, Loading, Problem, ReaderIcon } from "./ui";
import { LiveBanner, LivePanel, Start } from "./start";
import { Picker, Runs } from "./runs";
import { Article, News } from "./news";
import { PlayView } from "./play";
import { ReplayView } from "./replay";
import { Learning } from "./learning";
import { Results } from "./results";
import { Benchmarks } from "./benchmarks";

const destinations = [
  { id: "replay", icon: StepForward, label: "Replay", page: ReplayView },
  { id: "play", icon: PencilLine, label: "Play", page: PlayView },
  { id: "learning", icon: ChartNoAxesCombined, label: "Learning", page: Learning },
  { id: "runs", icon: History, label: "Runs", page: Runs },
  { id: "news", icon: Newspaper, label: "News", page: News },
] as const;

function Header() {
  const { mark, view, run, busy, show, boot, day } = useApp();
  const chosen = run && (!run.done || run.unavailable) ? { run: boot.default_run || "", position: boot.position || 1 } : mark;
  const newsDay = view === "news" && day ? day : runDate(run?.id === chosen.run ? run : undefined, chosen.position);
  return <>
    <a href="#main-content" className="skip" onClick={event => {
      event.preventDefault(); document.getElementById("main-content")?.focus();
    }}>Skip navigation</a>
    <header className="app-bar">
      <div className="app-inner">
        <a href="#replay" className="home" aria-label="John Crossword home"><Brand /></a>
        <nav aria-label="Main">
          {destinations.map(({ id, icon: Icon, label }) =>
            <a key={id} href={href(id, id === "runs" ? mark : chosen, newsDay)}
              aria-current={view === id ? "page" : undefined}><Icon /><span>{label}</span></a>)}
        </nav>
        <div className="toolbar">
          <IconButton icon={CircleHelp} label="How it works" onClick={() => show("help")} />
          {boot.runs.some(r => r.source === "reference") &&
            <button className="results-button" aria-label="Study results" title="Study results" onClick={() => show("results")}>
              <ClipboardCheck /><span>Results</span>
            </button>}
          <button type="button" className="primary" onClick={() => show(busy ? "live" : "start")}>
            {busy ? <><Activity />View live</> : <><Plus />Run tests</>}
          </button>
        </div>
      </div>
    </header>
    <LiveBanner />
  </>;
}

function Footer() {
  const { show, boot } = useApp();
  return <footer>
    <button onClick={() => show("engine")}><span className="online" />Local engine · Python {boot.python}</button>
    <span>News by <a href="https://allindia.news/" target="_blank" rel="noreferrer">AllIndia.news</a>
      {" · "}<a href={boot.library.credit.license} target="_blank" rel="noreferrer">CC BY 4.0</a></span>
  </footer>;
}

function Help() {
  const { boot, show } = useApp();
  return <div className="reading help">
    <p className="lead">Can one crossword suit three different readers?</p>
    <p>The goal is <strong>5 or 6 correct entries out of 8 for each reader.</strong> A score of 7 is one word too easy. A score of 4 is one word too hard.</p>
    <section>
      <h3><UsersRound />Three views of one day</h3>
      <p>Each reader gets the same clues, an empty grid and all headlines. Only the text in their own subject is available in full.</p>
      {PEOPLE.map(who => <div className="reader-intro" key={who}>
        <ReaderIcon who={who} /><div><strong>{PERSON[who].name}</strong>
        <p>{PERSON[who].reads}. Stops after {boot.rules.limits[who]} misses in a row.</p></div></div>)}
    </section>
    <section>
      <h3><ScanSearch />Step through a decision</h3>
      <p>Select a reader, then a word on the grid. A correct guess confirms letters for future crossings. A blank counts as a miss. Open <b>Inspect guess</b> to compare all three readers on one clue and see the text they matched.</p>
      <p>The tabs show final scores. Drag the slider below the grid to follow each attempt, or restart with an empty grid. Green tiles in a guess mark letters supplied by earlier crossings.</p>
      <p>The smaller slider changes playback speed. Switching between Learning and Control keeps the same step and speed. Each creator may have chosen a different puzzle.</p>
      <p>Open <b>Play → Reader challenge</b> for one attempt per clue with a single reader’s news and miss limit. Compare your guesses when you finish. Free play lets you retry, reveal answers or print a blank grid.</p>
    </section>
    <section>
      <h3><GraduationCap />Only the creator learns</h3>
      <p>After each of five puzzles the creator updates five hit rates for different levels of access and headline support. These shape the next grid and clues. The control keeps its initial rates. The final three days use the fifth update without further learning.</p>
      <p>A benchmark repeats five-day practice trials. It uses the same reader logic and reuses identical control plays. Every trial starts over. Repeated dates do not create new evidence about other days.</p>
      <p>In <b>Run tests → Benchmark</b>, type an exact trial count or drag to a preset. Arrow keys change the count by one. Page Up and Page Down jump between presets. Open <b>Sampling settings</b> to adjust layouts, seed and search interval.</p>
      {boot.runs.some(r => r.source === "reference") &&
        <button className="text-action" onClick={() => show("results")}><ClipboardCheck />Study results and files</button>}
      <button className="text-action" onClick={() => show("engine")}><Monitor />Engine details</button>
    </section>
  </div>;
}

function EngineInfo() {
  const { boot: { library, python }, show } = useApp();
  return <div className="reading">
    <h3><Monitor />Local session</h3>
    <p>Python {python} serves these pages on loopback. Runs and history stay on this computer. Only source links you choose to follow open external sites.</p>
    <pre>python run.py</pre>
    <Disclosure title="Reproduce and verify" open>
      <pre>python run.py train</pre>
      <p>Run five learning rounds and their fixed controls.</p>
      <pre>python run.py reproduce</pre>
      <p>Rebuild those ten boards and the three final puzzles. Compare the results with the published reports.</p>
      <pre>python run.py verify</pre>
      <p>Check all 17 boards, including four follow-up boards, along with the dates, receipts and files.</p>
      <p>Run these commands in a writable checkout. Each records results in benchmarks.json. The last two require the final release. All three run offline.</p>
    </Disclosure>
    <Disclosure title="From articles to puzzles">
      <p>{n(library.totals.articles)} articles across {library.editions.length} dates supply {n(library.answers)} daily answers and {n(library.variants)} clue options. The editor works from the text and its stored linguistic analysis.</p>
      <p>Each construction search has a {n(library.settings.max_nodes)}-node budget. The creator considers up to {n(library.settings.layout_limit)} layouts, checks clue combinations and forecasts scores using each reader’s stopping rule.</p>
      <p>Training and final readers run in isolated Python processes. Practice benchmarks use equivalent pre-indexed reading for speed.</p>
    </Disclosure>
    <Disclosure title="Versions and credits">
      <Fingerprint label="Engine" text={library.engine} />
      <Fingerprint label="Reader" text={library.reader} />
      <p>The interface uses Next.js, React, Lucide icons, Hanken Grotesk, Atkinson Hyperlegible Next and Literata. <a className="text-action" href="/licenses.txt" target="_blank" rel="noreferrer">Read the licenses</a>.</p>
      <p>{library.credit.author} · CC BY 4.0. {library.credit.changes}</p>
    </Disclosure>
    <div className="button-row"><button className="text-action" onClick={() => show("help")}><BookOpen />How it works</button></div>
  </div>;
}

function Viewport({ view, children }: { view: View; children: ReactNode }) {
  return <main className={`wrap page-${view}`} id="main-content" tabIndex={-1}>{children}</main>;
}
type Updates = { live: Live | null; items?: Run[] };

function Dashboard({ boot }: { boot: Boot }) {
  const route = useLocation(boot);
  const { mark, view } = route;
  const [{ live, runs }, set] = useState({ live: boot.live, runs: boot.runs });
  const [overlay, show] = useState<Overlay>(null);
  const [source, open] = useState<SourceRef | null>(null);
  const [offline, disconnect] = useState(false);
  const [epoch, refresh] = useState(0);
  const [stale, markStale] = useState(false);
  const run = runs.find(r => r.id === mark.run);
  const busy = active(live?.status);
  const Page = destinations.find(d => d.id === view)!.page;
  useEffect(() => {
    document.title = `${destinations.find(d => d.id === view)!.label} · John Crossword`;
    window.scrollTo(0, 0);
    const handler = () => { show(null); open(null); };
    window.addEventListener("hashchange", handler);
    return () => window.removeEventListener("hashchange", handler);
  }, [view, mark.run, mark.position]);
  useEffect(() => {
    const abort = new AbortController();
    let timer: ReturnType<typeof setTimeout>;
    let counter = 0;
    let wasRunning = false;
    async function poll() {
      if (abort.signal.aborted) return;
      let delay = 3500;
      try {
        const full = !wasRunning || counter % 5 === 0;
        const opts = { signal: abort.signal };
        let next = await request<Updates>(full ? "/api/runs" : "/api/live", opts);
        const nowRunning = active(next.live?.status);
        if (!nowRunning && wasRunning && !next.items) next = await request<Updates>("/api/runs", opts);
        if (abort.signal.aborted) return;
        if (wasRunning && !nowRunning && next.live?.status === "completed") markStale(true);
        wasRunning = nowRunning;
        set(prev => ({ live: next.live, runs: next.items ?? prev.runs }));
        disconnect(false);
        counter++;
        delay = wasRunning && document.visibilityState === "visible" ? 380 : 3500;
      } catch {
        if (!abort.signal.aborted) disconnect(true);
      }
      if (!abort.signal.aborted) timer = setTimeout(poll, delay);
    }
    void poll();
    return () => { abort.abort(); clearTimeout(timer); };
  }, [epoch]);
  async function start(spec: RunSpec) {
    const result = await post<Updates>(boot, "/api/runs", spec);
    set(old => ({ ...old, live: result.live }));
    markStale(false); show("live"); refresh(x => x + 1);
  }
  async function control(id: string, action: Action) {
    const result = await post<Updates>(boot, `/api/runs/${id}/${action}`, {});
    set(old => ({ ...old, live: result.live }));
    if (action === "resume") { show("live"); markStale(false); }
    refresh(x => x + 1);
  }
  function panel(o: Overlay) {
    if (o === "live" || o === null) markStale(false);
    show(o);
  }
  const titles = { start: "Run tests", help: "How it works", engine: "About this engine", live: "Run progress", pick: "Choose a puzzle", results: "Study results", benchmarks: "Benchmark log" };
  return <Workspace.Provider value={{ ...route, boot, runs, live, run, busy, covered: !!(overlay || source),
    show: panel, offline, open, start, control }}>
    <Header />
    <Viewport view={view} key={view}>
      {boot.warnings?.map(item => <Problem key={item}>{item}</Problem>)}
      {run?.unavailable && view !== "runs" ? <Problem>This run requires its original engine and news.
        {" "}<a className="text-action" href={href("runs", mark)}>Open saved records</a>
      </Problem> : <Page key={view === "runs" ? mark.run : `${mark.run}/${mark.position}`} />}
      <Footer />
    </Viewport>
    {overlay && <Drawer key={overlay} close={() => panel(null)} title={titles[overlay]} wide={overlay === "results" || overlay === "benchmarks"}>
      {overlay === "start" ? <Start /> : overlay === "help" ? <Help /> : overlay === "engine" ? <EngineInfo /> :
        overlay === "results" ? <Results /> : overlay === "benchmarks" ? <Benchmarks /> :
        overlay === "pick" ? <Picker /> : live ? <LivePanel live={live} /> : <Loading />}
    </Drawer>}
    {source && <Article source={source} close={() => open(null)} />}
    {!overlay && !source && !busy && stale && live?.status === "completed" &&
      <button className="finished" onClick={() => panel("live")}><Play />Run complete · See results</button>}
  </Workspace.Provider>;
}

export function Shell() {
  const boot = useData<Boot>("/api/bootstrap");
  if (!boot.data) return <main className="splash"><Brand />
    {boot.error ? <Problem retry={boot.retry}>{boot.error}</Problem> : <Loading>Opening the local library…</Loading>}
  </main>;
  return <Dashboard boot={boot.data} />;
}
