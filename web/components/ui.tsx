import {
  ArrowUpRight, Check, ChevronDown, ChevronLeft, ChevronRight, CircleAlert, Clapperboard,
  Copy, ExternalLink, LoaderCircle, Newspaper, Trophy, X, type LucideIcon,
} from "lucide-react";
import { useEffect, useId, useLayoutEffect, useRef, useState, type ButtonHTMLAttributes, type ReactNode, type SelectHTMLAttributes } from "react";
import type { Person, Scores, Topic } from "@/lib/model";
import { PEOPLE } from "@/lib/model";
import { n, PERSON, target, TOPIC } from "@/lib/local";

export function IconButton({ label, icon: Icon, className = "", ...props }:
  ButtonHTMLAttributes<HTMLButtonElement> & { label: string; icon: LucideIcon }) {
  return <button type="button" title={label} aria-label={label} className={`icon-button ${className}`} {...props}><Icon /></button>;
}
export function Brand() {
  return <span className="brand"><span className="brand-mark" aria-hidden="true" />John Crossword</span>;
}
export function Select({ className = "", children, ...props }: SelectHTMLAttributes<HTMLSelectElement>) {
  return <span className={`select ${className}`}><select {...props}>{children}</select><ChevronDown /></span>;
}
export function TopicIcon({ topic }: { topic: Topic }) {
  const Icon = { sports: Trophy, entertainment: Clapperboard, current_affairs: Newspaper, other: Newspaper }[topic];
  return <Icon aria-hidden="true" />;
}
export function TopicName({ topic }: { topic: Topic }) {
  return <span className={`topic topic-${topic}`}><TopicIcon topic={topic} />{TOPIC[topic]}</span>;
}
export function ReaderIcon({ who }: { who: Person }) {
  return <span className={`reader-icon ${who}`}><TopicIcon topic={PERSON[who].topic} /></span>;
}
export function ScoreTriplet({ scores, labels = false }: { scores: Scores; labels?: boolean }) {
  return <span className="triplet">{PEOPLE.map(who => {
    const v = scores[who];
    const title = `${PERSON[who].name} solved ${v} of 8${target(v) ? ", in target" : ", outside target"}`;
    return <span key={who} title={title} aria-label={title} className={target(v) ? "on-target" : ""}>
      {labels && <TopicIcon topic={PERSON[who].topic} />}{v}
    </span>;
  })}</span>;
}
export function Loading({ children = "Loading…" }: { children?: ReactNode }) {
  return <div role="status" className="loading"><LoaderCircle className="spin" />{children}</div>;
}
export function Problem({ children, retry }: { children: ReactNode; retry?: () => void }) {
  return <div role="alert" className="problem"><CircleAlert /><span>{children}</span>
    {retry && <button onClick={retry} className="small-button">Retry</button>}</div>;
}
export function Remote<T>({ value, children, pending }: {
  value: { data?: T; error?: string; retry: () => void }; children: (data: T) => ReactNode; pending?: string;
}) {
  if (value.error) return <Problem retry={value.retry}>{value.error}</Problem>;
  if (value.data === undefined) return <Loading>{pending}</Loading>;
  return children(value.data);
}
export function Empty({ children, icon: Icon, action }: { children: ReactNode; icon: LucideIcon; action?: ReactNode }) {
  return <div className="empty"><Icon /><p>{children}</p>{action}</div>;
}
export function External({ href, children, className = "text-action" }: { href: string; children: ReactNode; className?: string }) {
  if (!/^https?:\/\//i.test(href)) return <span>{children}</span>;
  return <a href={href} target="_blank" rel="noreferrer noopener" className={className}>{children}<ExternalLink /></a>;
}
export function Drawer({ title, close, children, wide = false }: {
  title: string; close: () => void; children: ReactNode; wide?: boolean;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  const id = useId();
  // Close while the dialog is still connected so the browser can restore its trigger's focus.
  useLayoutEffect(() => {
    const node = ref.current!;
    node.showModal();
    const previous = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    return () => { node.close(); document.body.style.overflow = previous; };
  }, []);
  return <dialog className={wide ? "wide" : ""} aria-labelledby={id} ref={ref}
    onCancel={event => { event.preventDefault(); close(); }}
    onClick={event => { if (event.target === event.currentTarget && event.clientX < event.currentTarget.getBoundingClientRect().left) close(); }}>
    <div className="sheet">
      <div className="sheet-title"><h2 id={id}>{title}</h2><IconButton label="Close" icon={X} onClick={close} /></div>
      <div className="sheet-body">{children}</div>
    </div>
  </dialog>;
}
export function Fingerprint({ text, label }: { text: string; label: string }) {
  const [state, set] = useState<"copy" | "copied" | "select">("copy");
  useEffect(() => {
    if (state !== "copied") return;
    const timer = setTimeout(() => set("copy"), 1800);
    return () => clearTimeout(timer);
  }, [state]);
  async function copy() {
    try { await navigator.clipboard.writeText(text); set("copied"); }
    catch { set("select"); }
  }
  return <div className="hash"><span>{label}</span>
    {state !== "select" ? <button type="button" onClick={copy} title={text} aria-label={state === "copied" ? `Copied ${label}` : `Copy ${label} ${text.slice(0, 12)}…`}>
      {state === "copied" ? <><Check />Copied</> : <><code>{text.slice(0, 12)}…</code><Copy /></>}
    </button> : <input aria-label={label} readOnly value={text} onFocus={e => e.target.select()} />}
  </div>;
}
export function Pager({ offset, limit, total, onChange }: { offset: number; limit: number; total: number; onChange: (offset: number) => void }) {
  if (total <= limit && offset === 0) return null;
  return <div className="pager">
    <span>{total ? `${n(offset + 1)}–${n(Math.min(total, offset + limit))} of ${n(total)}` : "No results"}</span>
    <IconButton icon={ChevronLeft} label="Previous page" onClick={() => onChange(Math.max(0, offset - limit))} disabled={!offset} />
    <IconButton icon={ChevronRight} label="Next page" onClick={() => onChange(offset + limit)} disabled={offset + limit >= total} />
  </div>;
}
export function OpenLink({ href, children }: { href: string; children: ReactNode }) {
  return <a className="text-action" href={href}>{children}<ArrowUpRight /></a>;
}
export function Disclosure({ title, children, open, detail, reveal }: {
  title: string; children: ReactNode; open?: boolean; detail?: string; reveal?: boolean;
}) {
  return <details className="disclosure" open={open} onToggle={event => {
    if (reveal && event.currentTarget.open) event.currentTarget.scrollIntoView({ block: "nearest" });
  }}>
    <summary>{detail ? <><span>{title}</span><small>{detail}</small></> : title}<ChevronDown /></summary>
    <div>{children}</div>
  </details>;
}
