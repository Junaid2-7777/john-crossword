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

export function directionFocus(event: KeyboardEvent<HTMLDivElement>, info: BoardCell[], pick: (c: BoardCell) => void) {
  const btn = (event.target as HTMLElement).closest("button");
  if (!btn || btn.dataset.index === undefined) return;
  const at = Number(btn.dataset.index);
  const step = new Map([["ArrowUp", -9], ["ArrowDown", 9], ["ArrowLeft", -1], ["ArrowRight", 1]]).get(event.key);
  if (!step) return;
  event.preventDefault();
  let next = at + step;
  while (next >= 0 && next < 81 && (Math.abs(step) === 9 || info[next].r === info[at].r)) {
    if (info[next].slots.length) {
      pick(info[next]);
      event.currentTarget.querySelector<HTMLButtonElement>(`[data-index="${next}"]`)?.focus();
      return;
    }
    next += step;
  }
}
