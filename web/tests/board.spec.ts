import { expect, test } from "@playwright/test";
import { arrowMove, cells } from "../components/board";

test("arrow keys skip blocks and stop at the board edges", () => {
  const board = cells([
    { id: "1A", row: 1, col: 1, direction: "across", length: 3, clue: "" },
    { id: "2D", row: 1, col: 9, direction: "down", length: 3, clue: "" },
    { id: "3A", row: 2, col: 1, direction: "across", length: 3, clue: "" },
    { id: "4A", row: 9, col: 1, direction: "across", length: 3, clue: "" },
  ]);
  expect(arrowMove(board, 2, "ArrowRight")?.cell?.index).toBe(8);
  expect(arrowMove(board, 8, "ArrowLeft")?.cell?.index).toBe(2);
  expect(arrowMove(board, 9, "ArrowDown")?.cell?.index).toBe(72);
  expect(arrowMove(board, 72, "ArrowUp")?.cell?.index).toBe(9);
  expect(arrowMove(board, 8, "ArrowRight")).toEqual({ along: "A" });
  expect(arrowMove(board, 9, "ArrowLeft")).toEqual({ along: "A" });
  expect(arrowMove(board, 8, "ArrowUp")).toEqual({ along: "D" });
  expect(arrowMove(board, 72, "ArrowDown")).toEqual({ along: "D" });
  expect(arrowMove(board, 8, "Tab")).toBeUndefined();
});
