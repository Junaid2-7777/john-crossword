import { useId, type CSSProperties, type KeyboardEventHandler } from "react";
import { n } from "@/lib/local";
import { Select } from "./ui";

export function validInteger(raw: string, min: number, max: number) {
  const value = Number(raw);
  return raw !== "" && Number.isSafeInteger(value) && value >= min && value <= max;
}

type SliderProps = {
  label: string;
  min: number;
  max: number;
  value: number;
  onChange: (value: number) => void;
  step?: number | "any";
  valueText?: string;
  className?: string;
  disabled?: boolean;
  onKeyDown?: KeyboardEventHandler<HTMLInputElement>;
};

/** A native range keeps focus, arrow keys and pointer capture while the value changes. */
export function Slider({ label, min, max, value, onChange, step = 1, valueText, className = "",
  disabled, onKeyDown }: SliderProps) {
  const current = Math.max(min, Math.min(max, Number.isFinite(value) ? value : min));
  const fraction = max > min ? (current - min) / (max - min) : 0;
  return <input className={`slider ${className}`} type="range" min={min} max={max} step={step}
    aria-label={label} aria-valuetext={valueText} value={current} disabled={disabled || min >= max}
    style={{ "--fill": `${fraction * 100}%` } as CSSProperties}
    onKeyDown={onKeyDown} onChange={event => onChange(event.currentTarget.valueAsNumber)} />;
}

const speeds = Array.from({ length: 11 }, (_, i) => .5 + i * .25);

export function PlaybackSpeed({ speed, setSpeed, construction = false }: {
  speed: number; setSpeed: (value: number) => void; construction?: boolean;
}) {
  return <div className="pace">
    <Slider label={construction ? "Adjust placement speed" : "Adjust replay speed"} min={.5} max={3} step={.25}
      value={speed} valueText={`${speed}×`} onChange={setSpeed} />
    <Select className="speed" aria-label={construction ? "Construction speed" : "Playback speed"}
      value={speed} onChange={e => setSpeed(Number(e.target.value))}>
      {speeds.map(v => <option value={v} key={v}>{v}×</option>)}
    </Select>
  </div>;
}

type IntegerRangeProps = {
  label: string; sliderLabel: string; min: number; max: number;
  value: string; onChange: (value: string) => void; unit: string; suffix?: string;
  presets?: { label: string; values: number[] };
};

/** Give small and large experiments useful pointer travel. Every interval between
 * labeled presets is linear. Arrow keys still change the actual count by one. */
export function IntegerRange({ label, sliderLabel, min, max, value, onChange, unit, suffix = "", presets }: IntegerRangeProps) {
  const error = useId();
  const valid = validInteger(value, min, max);
  const actual = Math.max(min, Math.min(max, Number(value) || 0));
  const say = (v: number) => v === 0 ? "Fixed" : n(v);
  const text = actual === 0 ? "Keep the first layouts" : `${n(actual)} ${unit}${actual === 1 ? "" : "s"}${suffix}`;
  const marks = [min, ...(presets?.values || []).filter(v => v > min && v < max), max];
  const interval = Math.max(0, marks.findIndex(v => v >= actual) - 1);
  const position = interval + (actual - marks[interval]) / (marks[interval + 1] - marks[interval] || 1);
  function interpolate(p: number) {
    const left = Math.min(marks.length - 2, Math.floor(p));
    onChange(String(Math.round(marks[left] + (p - left) * (marks[left + 1] - marks[left]))));
  }
  const step: KeyboardEventHandler<HTMLInputElement> = event => {
    const keys: Record<string, number> = {
      ArrowLeft: actual - 1, ArrowRight: actual + 1, ArrowDown: actual - 1, ArrowUp: actual + 1,
      Home: min, End: max, PageUp: marks.find(v => v > actual) ?? max, PageDown: marks.findLast(v => v < actual) ?? min,
    };
    const next = keys[event.key];
    if (next === undefined) return;
    event.preventDefault();
    onChange(String(Math.max(min, Math.min(max, Math.round(next)))));
  };
  return <div className="quantity">
    <label>{label}
      <input type="number" autoComplete="off" inputMode="numeric" min={min} max={max} required
        aria-invalid={!valid} aria-describedby={valid ? undefined : error} value={value}
        onChange={e => onChange(e.target.value)} />
    </label>
    {presets && max > min ? <div className="marked-range" style={{ "--marks": marks.length } as CSSProperties}>
      <Slider label={sliderLabel} min={0} max={marks.length - 1} step="any" value={position} valueText={text}
        onChange={interpolate} onKeyDown={step} />
      <div className="presets" role="group" aria-label={presets.label}>
        {marks.map(x => <button type="button" key={x} aria-pressed={valid && Number(value) === x}
          onClick={() => onChange(String(x))}>{say(x)}</button>)}
      </div>
    </div> : <Slider label={sliderLabel} min={min} max={max} value={actual} valueText={text}
      onChange={v => onChange(String(v))} />}
    {!valid && <div id={error} className="wrong">Enter a whole number from {n(min)} to {n(max)}.</div>}
  </div>;
}
