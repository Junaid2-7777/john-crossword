import { CELL, pct } from "@/lib/local";
import type { Cell } from "@/lib/model";
import type { RateScope } from "@/lib/studies";
import { Slider } from "./range";

/** Sort by the actual results for this reader or date. The switches still use the original bit masks. */
export function RateSettings({ scope, cells, mask, choose }: {
  scope: RateScope; cells: Cell[]; mask: number; choose: (mask: number) => void;
}) {
  const values = scope.masks.map((item, id) => ({ id, distance: item.distance / scope.plays }));
  const fixed = values[0].distance;
  const ranked = values.sort((a, b) => a.distance - b.distance || a.id - b.id);
  const first = ranked[0].distance, last = ranked[ranked.length - 1].distance;
  const position = ranked.findIndex(item => item.id === mask);
  const selected = cells.filter((_, i) => mask & (1 << i));
  const height = (v: number) => pct(first === last ? .5 : (v - first) / (last - first), 4);
  const description = [
    `Setting ${position + 1} of ${ranked.length}`,
    `distance ${ranked[position].distance.toFixed(4)}`,
    selected.length ? selected.map(key => CELL[key]).join(", ") : "All fixed",
  ].join(". ");
  return <div className="rate-settings">
    <div className="between">
      <h4>All {ranked.length} settings by distance</h4>
      <span className="quiet">{selected.length} of {cells.length} rates learned</span>
    </div>
    <div className="settings-plot">
      <div aria-hidden="true">
        <i className="fixed-reference" style={{ bottom: height(fixed) }} />
        {ranked.map(({ id, distance }, index) => <i className={mask === id ? "setting-point chosen" : "setting-point"}
          key={id} style={{ left: pct(index / (ranked.length - 1), 4), bottom: height(distance) }} />)}
      </div>
      <Slider label="Rate setting by mean distance" min={1} max={ranked.length} value={position + 1}
        valueText={description} onChange={index => choose(ranked[index - 1].id)} />
    </div>
    <div className="settings-key">
      <span>Lowest {first.toFixed(4)}</span>
      <span><i />Fixed</span>
      <span>Highest {last.toFixed(4)}</span>
    </div>
  </div>;
}
