import { BookOpen, CircleCheck, CircleX, FileSearch, Minus, Newspaper, Search } from "lucide-react";
import { useState } from "react";
import { PEOPLE, type Person, type Result, type Word } from "@/lib/model";
import { CELL, human, n, pct, PERSON, stamp, useApp, when } from "@/lib/local";
import { longId } from "./board";
import { Disclosure, Drawer, External, Fingerprint, ReaderIcon, TopicName } from "./ui";

export function Passage({ text, answer }: { text: string; answer: string }) {
  const parts = text.split(new RegExp(`(\\b${answer}\\b)`, "ig"));
  return <>{parts.map((part, i) => i % 2 ? <mark key={i}>{part}</mark> : part)}</>;
}

export function Inspect({ who: initial, word, result, close }: {
  who: Person; word: Word; result: Result; close: () => void;
}) {
  const { open, boot } = useApp();
  const [who, select] = useState(initial);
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
  return <Drawer title={`${longId(word.id)} · Decision record`} close={close} wide>
    <div className="reading">
      <h3 className="inspect-clue">{word.clue} ({word.answer.length})</h3>
      <div className="same-clue" role="group" aria-label="Compare readers on this clue">
        {PEOPLE.map(id => {
          const reader = PERSON[id];
          const attempt = result.audits[id].attempts.find(item => item.word === word.id);
          const access = reader.topic === word.topic ? "Full article" : "Headline only";
          const outcome = !attempt ? "Skipped" : !attempt.guess ? "Blank" : attempt.hit ? "Correct" : "Miss";
          return <button key={id} className={id} aria-pressed={who === id} onClick={() => select(id)}
            aria-label={[reader.label, access, attempt?.guess, outcome].filter(Boolean).join(", ")}>
            <ReaderIcon who={id} />
            <span>{reader.label}<small>{access}</small></span>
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
      <section>
        <h3><Search />What the reader used</h3>
        {move ? <>
          <p>{move.reason}</p>
          {move.evidence && <blockquote>{ranked.length ? <Passage text={move.evidence} answer={ranked[0].word} /> : move.evidence}</blockquote>}
          <p className="quiet">The reader searches its own reading list. Its best match can come from another report.</p>
          {ranked.length > 0 && <div className="ranks">
            {ranked.map(item =>
              <div key={item.word}><strong>{item.word}</strong><span className="track"><span style={{ width: pct(Math.min(1, item.score), 2) }} /></span><span>{item.score.toFixed(3)}</span></div>)}
          </div>}
          <p className="quiet">{!ranked.length ? "No candidate matched the known letters and clue." :
            !move.pattern.includes(".") ? "The crossings supplied every letter." :
            (move.guess ? "Match scores rank text overlap." : "The reader left this blank. The best candidates are shown above.") +
            (ranked.length > 1 ? ` The top two scores were ${move.margin.toFixed(3)} apart.` : " One candidate remained.")}</p>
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
