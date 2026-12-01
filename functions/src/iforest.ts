// Minimal Isolation Forest (Liu, Ting and Zhou, 2008) — fitted nightly per site, scored per event.
type Node = { f: number; s: number; l: number; r: number } | { size: number };
export interface Forest { trees: Node[][]; sample: number }

const c = (n: number) => (n <= 1 ? 0 : 2 * (Math.log(n - 1) + 0.5772156649) - (2 * (n - 1)) / n);

function grow(X: number[][], depth: number, limit: number, nodes: Node[]): number {
  const id = nodes.length;
  if (depth >= limit || X.length <= 1) { nodes.push({ size: X.length }); return id; }
  const dims = X[0].length;
  for (let tries = 0; tries < 8; tries++) {
    const f = Math.floor(Math.random() * dims);
    let lo = Infinity, hi = -Infinity;
    for (const x of X) { lo = Math.min(lo, x[f]); hi = Math.max(hi, x[f]); }
    if (hi <= lo) continue;
    const s = lo + Math.random() * (hi - lo);
    nodes.push({ f, s, l: -1, r: -1 });
    const L = X.filter((x) => x[f] < s), R = X.filter((x) => x[f] >= s);
    const l = grow(L, depth + 1, limit, nodes), r = grow(R, depth + 1, limit, nodes);
    (nodes[id] as { l: number; r: number }).l = l;
    (nodes[id] as { l: number; r: number }).r = r;
    return id;
  }
  nodes.push({ size: X.length });
  return id;
}

export function fit(X: number[][], trees = 50, sample = 128): Forest {
  const ψ = Math.min(sample, X.length), limit = Math.ceil(Math.log2(Math.max(ψ, 2)));
  const out: Node[][] = [];
  for (let t = 0; t < trees; t++) {
    const S = Array.from({ length: ψ }, () => X[Math.floor(Math.random() * X.length)]);
    const nodes: Node[] = [];
    grow(S, 0, limit, nodes);
    out.push(nodes);
  }
  return { trees: out, sample: ψ };
}

function pathLength(x: number[], nodes: Node[]): number {
  let i = 0, depth = 0;
  for (;;) {
    const n = nodes[i];
    if ("size" in n) return depth + c(n.size);
    i = x[n.f] < n.s ? n.l : n.r;
    depth++;
  }
}

/** Anomaly score in (0, 1]; ≈ 0.5 is ordinary, → 1 is isolated quickly (anomalous). */
export function score(x: number[], forest: Forest): number {
  const mean = forest.trees.reduce((s, t) => s + pathLength(x, t), 0) / forest.trees.length;
  return Math.pow(2, -mean / c(forest.sample));
}
