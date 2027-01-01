import { useState } from "react";
import type { CSSProperties, PointerEvent } from "react";
import { n, pct, TOPIC, when } from "@/lib/local";
import { TOPICS, type Day } from "@/lib/model";
import { Slider } from "./range";

/** Scrubbing previews the whole archive. Only the chosen edition loads its articles. */
export function EditionVolume({ editions, selected, select }: {
  editions: Day[]; selected: Day; select: (date: string) => void;
}) {
  const [preview, setPreview] = useState<number | null>(null);
  if (editions.length < 2) return null;
  const index = preview ?? editions.indexOf(selected);
  const active = editions[index];
  const last = editions.length - 1;
  const peak = Math.max(1, ...editions.map(day => day.articles));
  const describe = (day: Day) => [
    when(day.date), `${n(day.articles)} articles`, ...TOPICS.map(t => `${TOPIC[t]} ${n(day.counts[t] || 0)}`),
  ].join(", ");

  function change(value: number) {
    if (preview === null) select(editions[value].date);
    else setPreview(value);
  }
  function commit(event: PointerEvent<HTMLDivElement>) {
    if (preview === null || !(event.target instanceof HTMLInputElement)) return;
    select(editions[event.target.valueAsNumber].date);
    setPreview(null);
  }
  return <section className="edition-volume" aria-label="Articles by edition and topic">
    <div className="between">
      <h3>Articles by edition</h3>
      <span>{when(active.date, "tiny")} <b>{n(active.articles)}</b></span>
    </div>
    <div className="volume-plot" onPointerDownCapture={() => setPreview(index)}
      onPointerUp={commit} onPointerCancel={() => setPreview(null)} onBlur={() => setPreview(null)}>
      <div className="volume-bars" aria-hidden="true" style={{ "--steps": last } as CSSProperties}>
        {editions.map((date, i) => <div key={date.date} className={i === index ? "current" : ""}
          style={{ left: pct(i / last, 4) }}>
          {TOPICS.map(topic => <i key={topic} className={`topic-${topic}`}
            style={{ height: pct((date.counts[topic] || 0) / peak, 5) }} />)}
        </div>)}
      </div>
      <Slider label="Browse news editions" min={0} max={last} value={index}
        valueText={describe(active)} onChange={change} />
    </div>
    <div className="volume-axis" aria-hidden="true">
      <span>{when(editions[0].date, "tiny")}</span><span>{when(editions[last].date, "tiny")}</span>
    </div>
    <dl aria-label={`All articles on ${when(active.date)}`}>
      {TOPICS.map(topic => <div className={`topic-${topic}`} key={topic}>
        <dt>{TOPIC[topic]}</dt><dd>{n(active.counts[topic] || 0)}</dd>
      </div>)}
    </dl>
  </section>;
}
