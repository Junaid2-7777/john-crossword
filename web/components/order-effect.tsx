import { ArrowRight, Check, ChevronDown, CircleDot, Minus, Shuffle, X } from "lucide-react";
import { useState } from "react";
import { n, pathFor, pct, PERSON, useData } from "@/lib/local";
import type { Mark, Move, Person, Result, Word } from "@/lib/model";
import { longId, path } from "./board";
import { Slider } from "./range";
import { Remote } from "./ui";

type Witness = { order: string[]; attempts: Pick<Move, "word" | "guess">[]; gave_up: boolean };
export type OrderAnalysis = {
  scores: number[]; stops: number[]; attempts: number[]; actual: number;
  first_wave: number; ceiling: number; waves: string[][]; witnesses: Record<string, Witness>;
};
type Turn = Pick<Move, "word" | "guess" | "hit" | "pattern">;
type Reader = { who: Person; result: Result };
type PanelProps = Reader & { onOpen?: () => void };

// The engine supplies every guess. Only earlier confirmed hits can supply crossing letters.
function exampleMoves(words: Word[], example: Witness): Turn[] {
  const known = new Map<number, string>();
  return example.attempts.map(({ word, guess }) => {
    const entry = words.find(w => w.id === word)!;
    const indices = path(entry);
    const pattern = indices.map(cell => known.get(cell) ?? ".").join("");
    const hit = guess === entry.answer;
    if (hit) indices.forEach((cell, i) => known.set(cell, guess[i]));
    return { word, guess, hit, pattern };
  });
}

function verdict(move?: Turn) {
  return !move ? "Skipped" : move.hit ? "Correct" : move.guess ? "Miss" : "Blank";
}

function limitNote(example: number, recorded: number) {
  if (!example && !recorded) return "Both orders finished without reaching the miss limit.";
  if (example === recorded) return `Both orders reached the miss limit on step ${example}.`;
  if (example && recorded) return `Miss limit on step ${example} in the example and step ${recorded} in the recorded play.`;
  return `Only the ${example ? "example" : "recorded play"} reached the miss limit, on step ${example || recorded}.`;
}

function Crossings({ turn }: { turn?: Turn }) {
  if (!turn) return "—";
  const known = [...turn.pattern].flatMap((letter, i) => letter === "." ? [] : [`${letter} at position ${i + 1}`]);
  return <span role="img" aria-label={known.join(", ") || "No crossing letters"}>
    {turn.pattern.replaceAll(".", "·")}
  </span>;
}

function Walkthrough({ example, who, result, score }: Reader & { example: Witness; score: number }) {
  const [step, move] = useState(1);
  const index = step - 1;
  const actual = result.audits[who].attempts;
  const rows = [
    { label: "Example", order: example.order, moves: exampleMoves(result.choice.words, example), limit: example.gave_up },
    { label: "Recorded", order: actual.map(m => m.word), moves: actual,
      limit: result.puzzle.plays.find(play => play.persona === who)!.gave_up },
  ];
  const description = rows.map(row => {
    const item = row.moves[index];
    return row.label + (item ? ` ${longId(item.word)}, ${verdict(item)}` : " skipped");
  });
  return <section className="order-walk">
    <div className="between">
      <h3>Example with {score} solved</h3>
      <span>Step <b>{step}</b> of 8</span>
    </div>
    <div className="order-strip">
      <div>{rows.map(row => <strong key={row.label}>{row.label}</strong>)}</div>
      <div>
        {rows.map(row => <ol key={row.label} aria-label={row.label + " order"}>
          {example.order.map((_, i) => {
            const item = row.moves[i];
            const Icon = !item ? Minus : item.hit ? Check : X;
            return <li key={i} aria-current={index === i ? "step" : undefined}
              className={!item ? "skipped" : item.hit ? "right" : "wrong"}>
              {row.order[i] || "—"}<Icon aria-hidden /><span className="sr-only"> {verdict(item)}</span>
            </li>;
          })}
        </ol>)}
        <Slider label="Clue order step" min={1} max={8} value={step} onChange={move}
          valueText={`Step ${step} of 8. ${description.join(". ")}`} />
      </div>
    </div>
    <table aria-label={`Guesses at step ${step}`}>
      <thead><tr><th>Order</th><th>Entry</th><th>Crossings</th><th>Guess</th><th>Result</th><th>Solved</th></tr></thead>
      <tbody>{rows.map(row => {
        const item = row.moves[index];
        return <tr key={row.label}>
          <th scope="row">{row.label}</th><td>{row.order[index] || "—"}</td>
          <td className="order-pattern"><Crossings turn={item} /></td><td>{item?.guess || "—"}</td>
          <td className={!item ? "skipped" : item.hit ? "right" : "wrong"}>{verdict(item)}</td>
          <td>{row.moves.slice(0, step).filter(m => m.hit).length}</td>
        </tr>;
      })}</tbody>
    </table>
    <p className="quiet">{limitNote(rows[0].limit ? rows[0].moves.length : 0, rows[1].limit ? actual.length : 0)}</p>
  </section>;
}

function Scores({ data, who, result }: Reader & { data: OrderAnalysis }) {
  const [score, select] = useState(data.ceiling);
  const peak = Math.max(...data.scores);
  const total = data.scores.reduce((sum, count) => sum + count, 0);
  const share = data.scores[score] / total;
  const percent = share < .001 ? "<0.1%" : share > .999 && share < 1 ? ">99.9%" : pct(share, 1);
  const early = total - data.attempts[8];
  return <>
    <div className="order-columns">
      <section className="order-scores">
        <div className="between">
          <h3>Scores across {n(total)} orders</h3>
          <button type="button" className="text-action" onClick={() => select(data.actual)} title="Select the recorded score">
            <CircleDot />Recorded {data.actual}
          </button>
        </div>
        {peak < total && <p>Choose a score to see an example.</p>}
        <div className="order-bars" role="group" aria-label="Select a score to see an example">
          <div aria-hidden><span>{n(peak)}</span><span>Solved</span><span>Orders</span></div>
          {data.scores.map((count, i) => <button key={i} type="button" disabled={!count}
            onClick={() => select(i)} aria-pressed={i === score}>
            <span aria-hidden><i style={{ height: pct(count / peak, 5) }} /></span>
            <b>{i}<span className="sr-only"> solved. </span>{i === data.actual && <i />}</b>
            <span>{n(count)}<span className="sr-only"> {count === 1 ? "order" : "orders"}{i === data.actual && ", recorded score"}</span></span>
          </button>)}
        </div>
        <p role="status">{share === 1 ? <b>Every order solved {score}.</b> :
          <><b>{score} solved</b> in {percent} of orders.</>}{" "}
          {data.stops[score] ? `${n(data.stops[score])} of ${n(data.scores[score])}` : "None"} reached the miss limit.</p>
      </section>
      <Walkthrough who={who} result={result} score={score} example={data.witnesses[score]} />
    </div>
    <div className="order-waves">
      <b>Maximum {data.ceiling} of 8</b>
      <span>{data.first_wave} correct without crossings {data.first_wave > 0 && <strong>{data.waves[0].join(", ")}</strong>}</span>
      {data.waves.slice(1).map(group => <span key={group[0]}><ArrowRight aria-hidden />
        {group.length} more with crossings <strong>{group.join(", ")}</strong></span>)}
    </div>
    <p className="order-note quiet">This check uses hindsight and the same guessing and stopping rules.
      {" "}{early > 0 && <>{n(early)} orders ended early. Orders that differ only after stopping still count separately.{" "}</>}
      The saved play, official score and learning stay unchanged.</p>
  </>;
}

function Panel({ url, who, result, onOpen, control }: PanelProps & { url: string; control?: boolean }) {
  const [requested, request] = useState(false);
  const value = useData<OrderAnalysis>(requested ? url : null);
  return <details className="order-effect" onToggle={event => {
    if (event.currentTarget.open) {
      onOpen?.();
      request(true);
      event.currentTarget.scrollIntoView({ block: "nearest" });
    }
  }}>
    <summary>
      <strong><Shuffle aria-hidden />Clue order</strong>
      <small>After play · {PERSON[who].name}{control && " · Fixed control"}</small>
      <span>Compare all 40,320 orders</span><ChevronDown aria-hidden />
    </summary>
    <Remote value={value} pending="Checking all clue orders…">{data =>
      <Scores data={data} who={who} result={result} />}</Remote>
  </details>;
}

export function OrderEffect({ mark, ...props }: PanelProps & { mark: Mark }) {
  const url = pathFor(mark) + (mark.control ? "/control" : "") + "/order/" + props.who;
  return <Panel key={url} url={url} control={mark.control} {...props} />;
}
