import type { Game, Mark } from "@/lib/model";
import { when } from "@/lib/local";
import { cells } from "./board";

// This sheet accepts only the public mask and clues, even after a reveal.
export function Paper({ game, mark }: { game: Game; mark: Mark }) {
  const archive = "allindia.news/news/" + game.date.replaceAll("-", "/") + "/index.md";
  return <div className="paper-copy" aria-hidden="true">
    <div className="paper-mast"><b>John Crossword</b><span>{when(game.date, "long")}</span></div>
    <svg viewBox="0 0 362 362" className="paper-grid">
      <rect width="362" height="362" fill="#141923" />
      {cells(game.slots).filter(tile => tile.slots.length).map(tile =>
        <g key={tile.index} transform={`translate(${tile.c * 40 + 1.6} ${tile.r * 40 + 1.6})`}>
          <rect width="38.8" height="38.8" fill="#fff" />
          {tile.number && <text x="2.2" y="10.2" fill="#141923" fontSize="10" fontWeight="650">{tile.number}</text>}
        </g>)}
    </svg>
    <div className="paper-list">
      {(["across", "down"] as const).map(direction => <div key={direction}>
        <h2>{direction}</h2>
        {game.slots.filter(slot => slot.direction === direction).map(slot =>
          <div className="paper-line" key={slot.id}>
            <b>{slot.id.slice(0, -1)}</b><span>{slot.clue} ({slot.length})</span>
          </div>)}
      </div>)}
    </div>
    <div className="paper-credit">
      <span>Clues adapted from AllIndia.news · CC BY 4.0<br />{archive}</span>
      <span>Check answers in Play{mark.control && " · Control"}<br />{mark.run} · puzzle {mark.position}</span>
    </div>
  </div>;
}
