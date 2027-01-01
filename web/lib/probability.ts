import type { Forecast } from "./model";

export type Outcome = { pattern: string; probability: number; stop: boolean };
export type ScorePaths = { cases: Outcome[]; mass: number; stopped: number };

// An independent enumeration of the small binary tree shown in the inspector.
// The creator uses dynamic programming. A stopped branch has no later outcomes.
export function outcomes(forecast: Forecast, limit: number): ScorePaths[] | null {
  const { order, word_probs: rates, distribution } = forecast;
  if (order.length !== 8 || new Set(order).size !== 8 || distribution.length !== 9 ||
      order.some(id => !(rates[id] > 0 && rates[id] < 1)) ||
      !Number.isInteger(limit) || limit < 1 || limit > 8) return null;
  const scores: ScorePaths[] = Array.from({ length: 9 }, () => ({ cases: [], mass: 0, stopped: 0 }));
  function add(pattern: string, probability: number, solved: number, misses: number) {
    const stop = misses === limit;
    if (stop || pattern.length === order.length) {
      const row = scores[solved];
      row.cases.push({ pattern, probability, stop });
      row.mass += probability;
      if (stop) row.stopped += probability;
      return;
    }
    const hit = rates[order[pattern.length]];
    add(pattern + "+", probability * hit, solved + 1, 0);
    add(pattern + "-", probability * (1 - hit), solved, misses + 1);
  }
  add("", 1, 0, 0);
  for (const row of scores) row.cases.sort((a, b) => b.probability - a.probability);
  const equal = (a: number, b: number) => Math.abs(a - b) < 1e-12;
  const weighted = (f: (n: number) => number) => scores.reduce((a, r, n) => a + f(n) * r.mass, 0);
  const agree =
    scores.every((r, i) => equal(r.mass, distribution[i])) &&
    equal(weighted(() => 1), 1) &&
    equal(weighted(n => n), forecast.expected_solved) &&
    equal(weighted(n => Math.max(0, 5 - n, n - 6)), forecast.expected_distance) &&
    equal(scores[5].mass + scores[6].mass, forecast.in_band_probability) &&
    equal(scores.reduce((a, r) => a + r.stopped, 0), forecast.stop_probability);
  return agree ? scores : null;
}
