import type { CSSProperties, KeyboardEvent } from "react";
import type { BlankSlot, Result, Slot } from "@/lib/model";

export type BoardCell = {
  index: number; r: number; c: number; number?: string; slots: string[];
};
export function path(slot: Slot & { length?: number; answer?: string }) {
  const start = (slot.row - 1) * 9 + slot.col - 1;
  return Array.from({ length: slot.length ?? slot.answer?.length ?? 0 },
    (_, i) => start + (slot.direction === "across" ? i : 9 * i));
}
export function cells(slots: (BlankSlot | Result["choice"]["words"][number])[]) {
  const result: BoardCell[] = Array.from({ length: 81 }, (_, index) =>
    ({ index, r: Math.floor(index / 9), c: index % 9, slots: [] }));
  for (const slot of slots) {
    path(slot).forEach((at, i) => {
      if (!i) result[at].number = slot.id.slice(0, -1);
      result[at].slots.push(slot.id);
    });
  }
  return result;
}
export function longId(id: string) {
  return id.slice(0, -1) + (id.endsWith("A") ? " Across" : " Down");
}
type Props = {
  info: BoardCell[]; word: string; letters: Record<number, string>; cursor?: number;
  bad?: Set<number>; good?: Set<number>; revealed?: Set<number>; clue?: boolean;
  onPick: (cell: BoardCell) => void; onKey?: (event: KeyboardEvent<HTMLDivElement>) => void;
  last?: boolean; description: string;
};

export function Board({ info, word, cursor, letters, bad, good, revealed, onPick, onKey, description, last }: Props) {
  const focusAt = cursor ?? info.find(c => c.slots.includes(word))?.index;
  return <div className="board" role="group" aria-label={description} onKeyDown={onKey}>
    {info.map(cell => {
      const { slots, index, number } = cell;
      if (!slots.length) return <span aria-hidden="true" key={index} className="block" />;
      const selected = slots.includes(word);
      const current = cursor === index;
      const letter = letters[index] || "";
      const classes = ["tile", selected && "selected", current && "cursor",
        bad?.has(index) && "incorrect", good?.has(index) && "correct", revealed?.has(index) && "shown"]
        .filter(Boolean).join(" ");
      const entries = slots.map(longId).join(", ");
      const text = `${number ? number + " " : ""}${letter || "Empty"}, row ${cell.r + 1}, column ${cell.c + 1}, ${entries}${bad?.has(index) ? ", incorrect" : ""}`;
      return <button type="button" key={index} aria-label={text} aria-pressed={selected}
        tabIndex={index === focusAt ? 0 : -1} data-index={index}
        className={classes} onClick={() => onPick(cell)}>
        {number && <span className="number" aria-hidden="true">{number}</span>}{" "}
        {letter && <span className={last && selected ? "letter ink-in" : "letter"}
          style={{ "--at": (word.endsWith("A") ? cell.c : cell.r) } as CSSProperties}
          key={letter + (selected ? word : "")} aria-hidden="true">{letter}</span>}
      </button>;
    })}
  </div>;
}

const arrowSteps = new Map([["ArrowUp", -9], ["ArrowDown", 9], ["ArrowLeft", -1], ["ArrowRight", 1]]);

// Skip blocks without wrapping into another row. At an edge, free play can
// still switch direction on the current crossing even if there is no next tile.
export function arrowMove(info: BoardCell[], at: number, key: string) {
  const step = arrowSteps.get(key);
  if (!step) return;
  const along = Math.abs(step) === 9 ? "D" : "A";
  for (let next = at + step; info[next]; next += step) {
    const cell = info[next];
    if (along === "A" && cell.r !== info[at].r) break;
    if (cell.slots.length) return { along, cell };
  }
  return { along };
}

export function directionFocus(event: KeyboardEvent<HTMLDivElement>, info: BoardCell[], pick: (c: BoardCell) => void) {
  const btn = (event.target as HTMLElement).closest("button");
  if (!btn || btn.dataset.index === undefined) return;
  const move = arrowMove(info, Number(btn.dataset.index), event.key);
  if (!move) return;
  event.preventDefault();
  if (!move.cell) return;
  pick(move.cell);
  event.currentTarget.querySelector<HTMLButtonElement>(`[data-index="${move.cell.index}"]`)?.focus();
}
