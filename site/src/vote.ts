/** From the network's answers for each crop to one answer: evaluate.vote's "sharp" rule, in src/khatem/evaluate.py. */

/** A pattern and its share of all the votes. */
export type Match = { id: string, share: number };

/** One score per pattern from n crops' logits: the mean over the crops of each one's probability, weighted by how sure
 * the crop is (its best probability) to the given power. */
export function vote(logits: Float32Array, n: number, power: number): Float64Array {
  const m = logits.length / n, score = new Float64Array(m), p = new Float64Array(m);
  for (let i = 0; i < n; i++) {
    const row = logits.subarray(i * m, (i + 1) * m);
    let top = -Infinity, total = 0;
    for (const v of row) if (v > top) top = v;
    for (let j = 0; j < m; j++) total += p[j] = Math.exp(row[j] - top);
    const sure = (1 / total) ** power / total / n;   // the best crop's probability is 1 / total
    for (let j = 0; j < m; j++) score[j] += p[j] * sure;
  }
  return score;
}

/** The k best patterns, the best first. */
export function best(score: Float64Array, ids: string[], k: number): Match[] {
  const total = score.reduce((s, v) => s + v, 0);
  return [...score.keys()].sort((a, b) => score[b] - score[a] || a - b).slice(0, k).map(i => ({ id: ids[i], share: score[i] / total }));
}

/** Whether an engine's logits for the known images are the expected ones: the expected pattern's within the tolerance, and
 * no other above it by more than that, so a near tie is no failure. Anything that isn't a number is one. */
export function agrees(logits: Float32Array, want: { best: number[], logit: number[] }, tolerance = 0.5): boolean {
  const m = logits.length / want.best.length;
  return want.best.every((b, i) => {
    const row = logits.subarray(i * m, (i + 1) * m);
    return Math.abs(row[b] - want.logit[i]) <= tolerance && row.every(v => v <= row[b] + tolerance);
  });
}
