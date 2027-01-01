import type { Pairs, Summary } from "@/lib/model";
import { Slider } from "./range";

export type RoundScope = { mode: "all" | "matched" | "round"; round: number };
type Totals = Pick<Pairs, "adaptive" | "control" | "pairs">;

export function recordedRounds(summary: Summary) {
  return summary.rounds?.filter(row => row.pairs > 0).map(row => row.round) ?? [];
}

/** Use the recorded aggregates directly, even if a run stopped partway through a trial. */
export function comparison(summary: Summary, scope: RoundScope): Totals | undefined {
  if (scope.mode === "matched") return summary.matched;
  if (scope.mode === "round") return summary.rounds?.find(row => row.round === scope.round && row.pairs);
  const { adaptive, control, pairs } = summary;
  if (adaptive && control && pairs) return { adaptive, control, pairs };
}

export function ComparisonRounds({ label, rounds, scope, set, matched = true, all = true }: {
  label: string; rounds: number[]; scope: RoundScope; set: (scope: RoundScope) => void;
  matched?: boolean; all?: boolean;
}) {
  if (!rounds.length) return null;
  const choices = [
    { mode: "all", label: "All rounds", show: all },
    { mode: "matched", label: "Rounds 2–5", show: matched },
    { mode: "round", label: "By round", show: rounds.length > 1 },
  ] as const;
  return <div className="comparison-rounds">
    <div className="segment" role="group" aria-label={label + " scope"}>
      {choices.filter(choice => choice.show).map(choice => <button key={choice.mode} type="button"
        aria-pressed={scope.mode === choice.mode}
        onClick={() => set({ ...scope, mode: choice.mode })}>{choice.label}</button>)}
    </div>
    {scope.mode === "round" && <div className="comparison-slider">
      <strong>Round {scope.round}</strong>
      <Slider label={label + " round"} min={1} max={rounds.length} value={rounds.indexOf(scope.round) + 1}
        valueText={`Round ${scope.round}`} onChange={index => set({ ...scope, round: rounds[index - 1] })} />
    </div>}
  </div>;
}
