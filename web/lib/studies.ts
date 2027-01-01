import type { Budget, Cell, PerReader, Person } from "./model";

export type Revision = "baseline" | "revised" | "registered";
type Setting = {
  pairs: number; plays: number; attempts: number; articles: number; puzzles: number; sets: number;
  learning: number; fixed: number; joint_learning: number; joint_fixed: number;
};
type Entry = { date: string; slot: string; answer: string; persona: Person; source: string };
type Swap = {
  totals: {
    boards: { direct_all_in_band: number; indirect_all_in_band: number };
    all: {
      pairs: number; direct_hit: number; indirect_hit: number; direct_solved: number; indirect_solved: number;
      direct_in_band: number; indirect_in_band: number; entered_band: number; left_band: number;
    };
  };
  example: Entry & {
    arms: Record<"direct" | "indirect", {
      clue: string; score: number; attempts: { word: string; guess: string }[];
    }>;
  };
};
type Reading = {
  totals: Record<Budget, PerReader<{
    plays: number; solved: number; distance: number; in_band: number;
  }> & { boards: { count: number; all_in_band: number } }>;
  example: Entry & {
    clue: string; scores: number[]; attempts: Record<"10" | "full", { pattern: string; guess: string } | null>;
  };
};
type Band = { below: number; in_band: number; above: number; mean_distance: number };
export type Impact = {
  adaptive: Band; control: Band; plays: number; mean_distance_delta: number;
};
export type Breakdown = {
  dates: Record<string, Impact>;
  overall: Impact & { pairs: number; joint_gained: number; joint_lost: number };
  readers: PerReader<Impact>; without_date_range: [number, number];
  forecast: { matched_attempts: number; brier_delta: number; groups: Record<Cell, {
    attempts_all_rounds: number; hits_all_rounds: number;
    updated_brier_all_rounds: number | null; initial_brier_all_rounds: number | null; contribution: number;
  }> };
};
export type Comparison = "AB" | "AC" | "BD";
export type Arm = "A" | "B" | "C" | "D";
type Results = { puzzles: number; mean_distance: number; joint: number; in_band: number };
type Pair = {
  pairs: number; changed: number; closer: number; tie: number; worse: number; mean_distance_delta: number;
};
export type TenDays = {
  actual_attempts: number; actual_plays: number; unique_puzzles: number; unique_answer_sets: number;
  trials: number; arms: Record<Arm, string>;
  days_6_10: Record<Arm, Results>; days_7_10: Record<Arm, Results>;
  by_date: Record<string, Record<Arm, Results>>;
  contrasts: Record<Comparison, Pair & { by_date: Record<string, Pair> }>;
};
type RateSet = {
  distance: number; below: number; in_band: number; above: number; joint: number;
  changed: number; closer: number; tied: number; worse: number; skipped?: number;
};
export type RateScope = {
  decisions: number; plays: number; masks: RateSet[]; shares: Record<Cell, number>;
};
export type RateStudy = {
  source: { run: string }; cells: Cell[]; first_alternative: number | null;
  actual_plays: number; replayed_plays: number; added_plays: number; added_attempts: number;
  overall: RateScope; dates: Record<string, RateScope>; readers: PerReader<RateScope>;
};
type OrderSide = {
  actual_histogram: number[]; score_histogram: number[]; actual_distance: number; uniform_distance: number;
  // The exact joint counts can exceed Number.MAX_SAFE_INTEGER. Use the verified rate.
  actual_joint: number; uniform_joint_rate: number; joint_possible: number;
  no_order: number; order_dependent: number; every_order: number; low: number; high: number;
  first_wave: number; crossing_hits: number; ceiling_hits: number; actual_hits: number; gap_to_max: number;
  uniform_stop_rate: number; uniform_early_stop_rate: number; uniform_mean_untried: number;
};
export type OrderScope = {
  pairs: number; reader_cases: number; fixed: OrderSide; learning: OrderSide;
  actual_delta: number; uniform_delta: number;
};
export type OrderStudy = {
  digest: string; trials: number; distinct_boards: number; orders_per_reader: number;
  overall: OrderScope; dates: Record<string, OrderScope>; readers: PerReader<OrderScope>;
};
export type SequenceRow = {
  updates: number; schedules: number; reader_cases: number; distance_sum: number; distance: number;
  joint: number; below: number; in_band: number; above: number; skipped: number;
  changed: number; closer: number; tied: number; worse: number;
};
export type SequenceStudy = {
  schedules: number; scored_positions: number; prefix_positions: number;
  actual_plays: number; actual_attempts: number; distinct_boards: number;
  overall: SequenceRow[]; dates: Record<string, SequenceRow[]>; readers: PerReader<SequenceRow[]>;
  order_effect: {
    groups: number; orders_per_group: number; choice_changed: number; scores_changed: number;
    joint_changed: number; mean_range: number; max_range: number;
  };
};
export type Studies = {
  digest: string; variants: Swap; reading: Reading; breakdown: Breakdown; ten: TenDays;
  rates?: RateStudy; orders?: OrderStudy; sequence?: SequenceStudy;
  revisions: Record<Revision, Record<Budget, Setting>>;
};
