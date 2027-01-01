export const PEOPLE = ["sports_fan", "entertainment_fan", "current_affairs_fan"] as const;
export const TOPICS = ["sports", "entertainment", "current_affairs", "other"] as const;
export const CELLS = ["full_direct", "full_indirect", "headline_direct", "headline_indirect", "headline_partial"] as const;
export const VIEWS = ["replay", "learning", "runs", "news", "play"] as const;

export type Person = (typeof PEOPLE)[number];
export type Topic = (typeof TOPICS)[number];
export type Cell = (typeof CELLS)[number];
export type View = (typeof VIEWS)[number];
export type PerReader<T> = Record<Person, T>;
export type Scores = PerReader<number>;
export type Counts = Record<Cell, [number, number]>;
export type Policy = { counts: Counts; round: number };
export type Kind = "training" | "suite" | "practice" | "finals" | "audit";
export type Budget = "full" | "10" | "100";
export type Status = "preparing" | "running" | "pausing" | "paused" | "stopping" | "cancelled" |
  "interrupted" | "completed" | "failed";
export type Mark = { run: string; position: number; control?: boolean };
export type SourceRef = { day: string; id: string; span?: Span; answer?: string; excerpt?: string };
export type Page<T> = { items: T[]; total: number; offset: number };

export type RunSpec =
  | { kind: "training" }
  | { kind: "practice"; day: string; budget: Budget; seed: number; sample_size: number }
  | { kind: "suite"; block: string; trials: number; budget: Budget; seed: number; sample_size: number; refresh: number };
export type Config = {
  kind: Kind; days: string[]; budget: Budget; trials: number; seed: number;
  sample_size: number | null; block?: string; blocks?: string[][]; refresh?: number;
};
export type Run = {
  id: string; kind: Kind; config: Config; identity: string; status: Status; source: "reference" | "local";
  created: string; updated: string; elapsed: number; plays: number; attempts: number; done: number;
  total: number; error: string | null; unavailable?: boolean;
};
export type Side = {
  days: number; plays: number; mean_solved: number; solved_histogram: number[]; mean_distance: number;
  worst_distance: number; mean_worst_distance?: number; loss: number; in_band: number; in_band_rate: number; all_in_band: number;
  gave_up: number; early_stops: number; attempts: number; skipped: number; blanks: number; brier: number;
  frozen_brier?: number; brier_delta?: number;
};
export type Pairs = {
  pairs: number; changed: number; improved: number; tied: number; regressed: number;
  mean_distance_delta: number; adaptive: Side; control: Side;
};
export type Calibration = {
  attempts: number; brier: number; expected_calibration_error: number;
  bins: { lower: number; upper: number; attempts: number; hits: number;
    mean_probability: number | null; hit_rate: number | null; brier: number | null }[];
};
export type Summary = Partial<Side> & {
  adaptive?: Side; control?: Side; matched?: Pairs; explanation?: string; actual_plays?: number;
  personas?: Partial<PerReader<ScorePair>>;
  reused_plays?: number; trials?: number; completed_trials?: number; pairs?: number;
  dates?: string[]; rounds?: (Pairs & { round: number })[];
  unique_puzzles?: { adaptive: number; control: number; combined: number }; unique_plays?: number;
  unique_answer_sets?: number;
  construction?: { cycles: number; pools: number; layouts: number; combinations: number; nodes: number; reused_pools?: number };
  calibration?: { adaptive: Calibration; frozen?: Calibration };
  blocks?: { dates: string[]; pairs: number; matched: Pairs }[];
  exposure?: { adaptive: { unique_answers: number; unique_articles: number; repeated_puzzles: number } };
};
export type ScorePair = Record<"adaptive" | "control", Pick<Side, "plays" | "solved_histogram">>;
export type Manifest = {
  date: string; budget: Budget; edition_digest: string; bank_digest: string; digest: string;
  article_ids: string[]; counts: Record<Topic, number>; answers: string[]; pool_digest: string;
  pool: { combination_count: number; layout_count: number; signature_count: number; rejected_layouts: number };
  layout: { nodes: number; layouts: number; budget_exhausted: boolean }; layout_seed: number;
  max_nodes: number; layout_limit: number;
  reuse?: { source_seed: number; source_manifest: string; failure: { total_nodes: number } };
  fallback?: { reason: string; total_nodes: number; tier: { missing_topics: number; gap_limit: number; detail_gaps: number } };
};
export type RunDetail = Run & {
  summary: Summary | null; manifests: Record<string, Manifest> | null; digest?: string;
  initial_state?: Policy; frozen_state?: Policy; send_date?: string; training_digest?: string;
};
export type Row = {
  position: number; trial: number; round: number; date: string; scores: Scores; in_band: number;
  distance: number; gave_up: number; attempts: number; plays: number; control_scores: Scores | null;
  delta: number | null; changed: boolean | null; choice_id: string; digest: string;
};

export type Slot = { id: string; row: number; col: number; direction: "across" | "down"; clue: string };
export type BlankSlot = Slot & { length: number };
export type Game = { date: string; mask: string[]; slots: BlankSlot[] };
export type Word = Slot & { answer: string; article_id: string; topic: Topic; cue: "direct" | "indirect"; variant_index: number };
export type WireWord = Slot & { answer: string; topic: Topic; source: { title: string; url: string; published_date: string } };
export type Move = {
  word: string; guess: string; pattern: string; score: number; margin: number; reason: string;
  alternatives: { word: string; score: number }[]; hit: boolean; evidence: string; streak: number;
};
export type Audit = {
  attempts: Move[]; evidence_counts: { full_articles: number; headlines: number };
  board_hash: string; view_hash: string;
};
export type Forecast = {
  cells: Record<string, Cell>; distribution: number[]; expected_distance: number; expected_solved: number;
  in_band_probability: number; order: string[]; stop_probability: number; word_probs: Record<string, number>;
};
export type Selection = {
  combination_count: number; layout_count: number; signature_count: number; sample_size: number | null;
  state: Policy; seed: number; runner_up: null | { id: string; loss: number; quality: number };
};
export type Choice = {
  id: string; grid: string[]; words: Word[]; crossings: number; loss: number; quality: number; layout_id: string;
  forecast: PerReader<Forecast>; frozen_forecast: PerReader<Forecast>; selection: Selection;
  manifest_digest: string; sample_digest: string; edition_digest: string;
};
export type Metrics = {
  attempts: number; blanks: number; brier: number; frozen_brier: number; distances: Scores; gave_up: number;
  in_band: number; loss: number; mean_distance: number; solved: Scores; skipped: number; worst_distance: number;
};
export type Update = {
  round: number; rates_before: Record<Cell, number>; rates_after: Record<Cell, number>; delta: Counts;
  observations: { persona: Person; word: string; cell: Cell; hit: boolean; blank: boolean }[];
  explanation: string;
};
export type Result = {
  choice: Choice; metrics: Metrics; evidence: Record<string, Candidate>;
  puzzle: {
    grid: string[]; news_date: string; puzzle_id: string; words: WireWord[];
    plays: { persona: Person; gave_up: boolean; words_solved: number; attempts: { word: string; guess: string }[] }[];
  };
  audits: PerReader<Audit>;
};
export type Replay = Result & {
  header: Row; round: number; date: string; state_before: Policy; state_after: Policy;
  control?: Result; update?: Update; search_manifest?: Manifest;
  comparison?: { changed: boolean; layout_changed: boolean; answers_added: string[];
    answers_removed: string[]; clues_changed: string[]; mean_distance_delta: number; brier_delta: number };
};

export type Live = {
  id: string; config: Config; status: Status; phase: string; revision: number; done: number;
  total: number; plays: number; attempts: number; elapsed: number; date?: string; round?: number; trial?: number;
  prepared?: number; error?: string | null; moves?: (Move & { persona: Person })[]; grid?: string[];
  words?: Word[]; scores?: Scores | null; update?: Update; state?: Policy; latest?: Row;
  explanation?: string; adaptive?: Side | null; control?: Side | null; selection?: Selection;
  results?: { phase: string; date: string; round: number; scores: Scores }[];
};
export type Action = "pause" | "resume" | "cancel";
export type Credit = { author: string; license: string; changes: string; scope: string };
export type Bank = {
  answers: number; stories: number; variants: number; paired: number; rules: Record<string, number>;
  eligible_stories: number; eligible_terms: number; drafts: number; rejections: Record<string, number>;
  topics: Record<string, number>; cues: { direct: number; indirect: number };
};
export type Day = {
  date: string; group: Kind | "extra"; articles: number; references: number; words: number;
  digest: string; bank_digest: string; analysis_digest: string; bank: Bank; index_count: number;
  counts: Record<Topic, number>; excluded: Record<string, number>; retrieved_at: string;
};
export type Library = {
  editions: Day[]; blocks: string[][]; credit: Credit; engine: string; reader: string;
  settings: { layout_limit: number; max_nodes: number; layout_seed: number };
  totals: { articles: number; words: number; index_count: number; references: number };
  answers: number; variants: number;
};
export type Boot = {
  token: string; python: string; library: Library; runs: Run[]; live: Live | null; warnings?: string[];
  default_run: string | null; position: number | null; rules: { limits: Scores; training_available: boolean;
    reader: { minimum_score: number; minimum_lead: number };
    max_trials: number; max_seed: number; target: [number, number]; prior: Policy };
};
export type NewsRow = {
  id: string; topic: Topic; title: string; published_at: string; section: string; word_count: number;
  candidates: number; references: number;
};
export type Span = { field: "body" | "title"; start: number; end: number };
export type Variant = {
  anchors: string[]; clue: string; cue: string; excerpt?: string; evidence: Span;
  quality: number; rule: string; terms?: number; partial?: boolean;
};
export type Candidate = {
  answer: string; article_id: string; event_id: string; kind: string; mentions: number; quality: number;
  surface: string; titles: number; topic: Topic; variants: Variant[]; span: { body: number[]; title: number[] };
  published_at?: string; article_words?: number; section?: string; text_hash?: string;
};
export type Story = {
  article: {
    id: string; title: string; body: string; citations: string[]; published_at: string;
    updated_at: string; url: string; signals: string[]; section: string; topic: Topic; text_hash: string;
  };
  credit: Credit; candidates: Candidate[]; full_access: Person[];
};
