import { BookOpen, ChevronDown, CircleCheck, CircleX, FileSearch, Minus, Newspaper, Search } from "lucide-react";
import { useId, useRef, useState } from "react";
import { PEOPLE, type Person, type Result, type Word } from "@/lib/model";
import { CELL, human, n, pathFor, pct, PERSON, stamp, useApp, useData, when } from "@/lib/local";
import { longId } from "./board";
import { Ranking, type MatchExplanation } from "./ranking";
import { Disclosure, Drawer, External, Fingerprint, ReaderIcon, Remote, TopicName } from "./ui";

export function Passage({ text, answer }: { text: string; answer: string }) {
  const parts = text.split(new RegExp(`(\\b${answer}\\b)`, "ig"));
  return <>{parts.map((part, i) => i % 2 ? <mark key={i}>{part}</mark> : part)}</>;
}

export function Inspect({ who: initial, word, result, close }: {
  who: Person; word: Word; result: Result; close: () => void;
}) {
  const { open, boot, mark } = useApp();
  const [who, select] = useState(initial);
  const [expanded, expand] = useState(false);
  const [choice, choose] = useState(0);
  const matchId = useId();
  const matchSection = useRef<HTMLElement>(null);
  const person = PERSON[who];
  const audit = result.audits[who];
  const index = audit.attempts.findIndex(item => item.word === word.id);
  const move = audit.attempts[index];
  const ranked = !move ? [] : move.guess
    ? [{ word: move.guess, score: move.score }, ...move.alternatives]
    : move.alternatives;
  const story = result.puzzle.words.find(w => w.id === word.id)!.source;
  const detail = result.evidence[word.id];
  const option = detail.variants[word.variant_index];
  const full = person.topic === word.topic;
  const fore = result.choice.forecast[who];
  const seen = audit.evidence_counts;
  const { minimum_score: minimum, minimum_lead: lead } = boot.rules.reader;
  const hasMatch = move?.pattern.includes(".") && ranked.length > 0;
  const canExplain = !!move?.pattern.includes(".");
  const explaining = canExplain && expanded;
  const ranking = useData<MatchExplanation>(explaining
    ? pathFor(mark) + (mark.control ? "/control" : "") + "/ranking/" + who + "/" + word.id : null);
  const interactive = explaining && !!ranking.data;
  const exact = (value: number, limit: number) => value.toFixed(Math.abs(value - limit) < 0.0005 ? 6 : 3);
  return <Drawer title={`${longId(word.id)} · Decision record`} close={close} wide>
    <div className="reading inspection">
      <h3 className="inspect-clue">{word.clue} ({word.answer.length})</h3>
      <div className="same-clue" role="group" aria-label="Compare readers on this clue">
        {PEOPLE.map(id => {
          const reader = PERSON[id];
          const attempt = result.audits[id].attempts.find(item => item.word === word.id);
          const access = reader.topic === word.topic ? "Full article" : "Headline only";
          const outcome = !attempt ? "Skipped" : !attempt.guess ? "Blank" : attempt.hit ? "Correct" : "Miss";
          return <button key={id} className={id} aria-pressed={who === id} onClick={() => {
            if (who !== id) { select(id); choose(0); }
          }}
            aria-label={[reader.label, access, attempt?.guess, outcome].filter(Boolean).join(", ")}>
            <ReaderIcon who={id} />
            <span>{reader.label} <small>{access}</small></span>{" "}
            <strong>{attempt?.guess || outcome}</strong>
            {!attempt ? <Minus className="quiet" /> : attempt.hit ? <CircleCheck className="right" /> : <CircleX className="wrong" />}
          </button>;
        })}
      </div>
      <div className="reader-intro" aria-live="polite" aria-atomic="true">
        <ReaderIcon who={who} />
        <div><strong>{person.name} · {index < 0 ? "Skipped" : `Attempt ${index + 1}`}</strong><p>{n(seen.headlines)} headlines · {n(seen.full_articles)} full articles</p></div>
      </div>
      <dl className="facts">
        <div><dt>Before the guess</dt><dd className="spelled">{move ? move.pattern.replaceAll(".", "·") : "Skipped"}</dd></div>
        <div><dt>Guess</dt><dd>{move ? move.guess || "Blank" : "No attempt"}</dd></div>
        <div><dt>Answer</dt><dd>{word.answer}</dd></div>
        <div><dt>Miss streak</dt><dd>{move ? `${move.streak} of ${boot.rules.limits[who]}` : "Stopped"}</dd></div>
      </dl>
      <section ref={matchSection} className="match-section">
        <div className="between">
          <h3><Search />What the reader used</h3>
          {canExplain && <button type="button" className="small-button explain-match"
            aria-expanded={explaining} aria-controls={matchId} onClick={() => {
              if (!explaining) matchSection.current?.scrollIntoView({ block: "start", behavior: "instant" });
              expand(!explaining);
            }}>Explain match<ChevronDown /></button>}
        </div>
        {move ? <>
          <p>{move.reason}</p>
          {!interactive && move.evidence && <blockquote>{ranked.length ? <Passage text={move.evidence} answer={ranked[0].word} /> : move.evidence}</blockquote>}
          {!interactive && <p className="quiet">The reader searches its own reading list. Its best match can come from another report.</p>}
          {hasMatch && <div className="rank-limits" role="group" aria-label="Reader thresholds">
            <span><i aria-hidden="true" />Minimum match <b>{minimum.toFixed(3)}</b></span>
            <span>Required lead <b>{lead.toFixed(3)}</b></span>
          </div>}
          {ranked.length > 0 && <div className="ranks" role="group" aria-label="Recorded matches">
            {ranked.map((item, i) => {
              const line = <>
                <strong>{item.word}</strong>
                <span className="track" aria-hidden="true">
                  <span style={{ width: pct(Math.min(1, item.score), 2) }} />
                  {hasMatch && <i style={{ left: pct(minimum, 2) }} />}
                </span>
                <span>{exact(item.score, minimum)}</span>
              </>;
              return interactive ? <button key={item.word} type="button" aria-pressed={i === choice}
                onClick={() => choose(i)}>{line}</button> : <div key={item.word}>{line}</div>;
            })}
          </div>}
          <p className="quiet">{!ranked.length ? "No candidate matched the known letters and clue." :
            !move.pattern.includes(".") ? "The crossings supplied every letter." :
            (ranked.length > 1 ? `The top two scores were ${exact(move.margin, lead)} apart.` : "One candidate remained.") +
            (/^\.+$/.test(move.pattern) ? " With no confirmed letters the reader also needs two matching clue terms." : "")}</p>
          {canExplain && <div id={matchId} hidden={!explaining}>
            {explaining && <Remote value={ranking} pending="Checking the reader’s matches…">
              {data => <Ranking data={data} clueArticle={word.article_id} selected={choice} choose={choose} />}
            </Remote>}
          </div>}
        </> : <p>The reader stopped after {boot.rules.limits[who]} consecutive misses. This entry contributed no evidence to learning.</p>}
      </section>
      <section>
        <h3><FileSearch />What the creator predicted</h3>
        <dl className="facts">
          <div><dt>Clue group</dt><dd>{CELL[fore.cells[word.id]]}</dd></div>
          <div><dt>Chance of a hit</dt><dd>{pct(fore.word_probs[word.id], 1)}</dd></div>
        </dl>
        <p>At the initial rates, the creator would have predicted {pct(result.choice.frozen_forecast[who].word_probs[word.id], 1)} for this same clue. Only the referee can confirm a hit.</p>
        {option.terms != null && <p className="quiet">{option.anchors.length} of {option.terms} informative terms also appear in the headline{option.anchors.length ? " · " + option.anchors.join(", ") : ""}.</p>}
      </section>
      <section>
        <h3><Newspaper />Where the clue came from</h3>
        <TopicName topic={word.topic} />
        <p className="source-title">{story.title}</p>
        <p className="quiet">{when(story.published_date)} · {detail.published_at && stamp(detail.published_at, true)} · AllIndia.news</p>
        <blockquote><Passage text={option.excerpt || ""} answer={word.answer} /></blockquote>
        <p>The editor used the {option.evidence.field === "title" ? "headline" : "article body"}.
          {" "}{full ? "This reader could read the whole article." : "This reader could read only the headline of this article."}</p>
        <div className="button-row">
          <button className="secondary" onClick={() => open({
            day: story.published_date, id: word.article_id, span: option.evidence, answer: word.answer,
          })}><BookOpen />Read article</button>
          <External href={story.url}>Original</External>
        </div>
      </section>
      <Disclosure title="Clue construction">
        {detail.variants.map((v, i) => <div className="variant" key={i}>
          <strong>{human(v.rule)} · {human(v.cue)}{i === word.variant_index && " · Selected"}</strong>
          <p>{v.clue}</p>
          <span className="quiet">Characters {v.evidence.start}–{v.evidence.end} in {v.evidence.field}. {v.anchors.length ? "Shared terms include " + v.anchors.join(", ") + "." : "No shared headline terms."}</span>
        </div>)}
      </Disclosure>
      <Disclosure title="Verify the inputs">
        <Fingerprint label="Shared masked board" text={audit.board_hash} />
        <Fingerprint label="Permitted reading" text={audit.view_hash} />
        {detail.text_hash && <Fingerprint label="Source text" text={detail.text_hash} />}
        <Fingerprint label="Selected puzzle" text={result.choice.id} />
      </Disclosure>
    </div>
  </Drawer>;
}
