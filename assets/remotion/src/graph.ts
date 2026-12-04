// Layout and edge routing shared by the Architecture and Data Model diagrams.
import type { Box } from "./types";

export type Rect = { x: number; y: number; w: number; h: number };
export type Pt = { x: number; y: number };
type Edge = { from: string; to: string };

/** Longest-path layer of each node, ignoring edges that close a cycle. */
export function layers(ids: string[], edges: Edge[]): number[] {
  const index = new Map(ids.map((id, i) => [id, i]));
  const adj: number[][] = ids.map(() => []);
  for (const e of edges) {
    const a = index.get(e.from);
    const b = index.get(e.to);
    if (a !== undefined && b !== undefined && a !== b) adj[a].push(b);
  }
  const state = ids.map(() => 0);
  const dag: number[][] = ids.map(() => []);
  const visit = (u: number) => {
    state[u] = 1;
    for (const v of adj[u]) {
      if (state[v] === 1) continue; // back edge
      dag[u].push(v);
      if (state[v] === 0) visit(v);
    }
    state[u] = 2;
  };
  ids.forEach((_, i) => state[i] === 0 && visit(i));
  const layer = ids.map(() => 0);
  for (let k = 0; k < ids.length; k++) {
    dag.forEach((vs, u) => vs.forEach((v) => (layer[v] = Math.max(layer[v], layer[u] + 1))));
  }
  return layer;
}

/**
 * Left-to-right columns by layer when that fits, else rows by layer, else a grid.
 * With `roomiest`, picks whichever of those gives the nodes the most area (used for
 * entity cards, which need height more than a left-to-right reading order).
 * `size(i, w, h)` returns the box of node i given the room it has. `minGap` widens the
 * space between columns (for edge labels) as far as the nodes can spare it.
 */
export function layout(
  ids: string[],
  edges: Edge[],
  box: Box,
  size: (i: number, w: number, h: number) => { w: number; h: number },
  roomiest = false,
  minGap = 0,
): Rect[] {
  const layer = layers(ids, edges);
  const count = Math.max(...layer) + 1;
  const groups: number[][] = Array.from({ length: count }, () => []);
  layer.forEach((l, i) => groups[l].push(i));
  const widest = Math.max(...groups.map((g) => g.length));
  const index = new Map(ids.map((id, i) => [id, i]));
  const parents: number[][] = ids.map(() => []);
  for (const e of edges) {
    const a = index.get(e.from);
    const b = index.get(e.to);
    if (a !== undefined && b !== undefined && layer[a] < layer[b]) parents[b].push(a);
  }

  const build = (mode: "cols" | "rows" | "grid"): Rect[] => {
    const rects: Rect[] = new Array(ids.length);
    const place = (i: number, cx: number, cy: number, roomW: number, roomH: number) => {
      const { w, h } = size(i, roomW, roomH);
      rects[i] = { x: cx - w / 2, y: cy - h / 2, w, h };
    };
    if (mode === "cols") {
      const colW = box.width / count;
      const base = count >= 4 ? 100 : 150;
      const gap = Math.max(base, Math.min(minGap, colW - 210));
      groups.forEach((g, c) => {
        const rowH = box.height / g.length;
        const hs = g.map((i) => size(i, colW - gap, rowH - 36).h);
        // room between nodes of a column for edges and their labels, when the column has it
        const SPACE = g.length > 1 ? Math.max(36, Math.min(90, (box.height - hs.reduce((a, b) => a + b, 0)) / (g.length + 1))) : 36;
        // Sit each node level with the nodes that point at it, so edges stay short and
        // don't cut across the column; then push them apart until none overlap.
        const want = g.map((i, r) => {
          const ps = parents[i].map((p) => rects[p]).filter(Boolean);
          return c > 0 && ps.length ? ps.reduce((sum, p) => sum + p.y + p.h / 2, 0) / ps.length : rowH * (r + 0.5);
        });
        const order = g.map((_, r) => r).sort((x, y) => want[x] - want[y] || x - y);
        const ys: number[] = new Array(g.length);
        order.forEach((r, k) => {
          const prev = k ? order[k - 1] : -1;
          ys[r] = prev < 0 ? Math.max(want[r], hs[r] / 2) : Math.max(want[r], ys[prev] + (hs[prev] + hs[r]) / 2 + SPACE);
        });
        const last = order[order.length - 1];
        const over = ys[last] + hs[last] / 2 - box.height;
        if (over > 0) order.forEach((r) => (ys[r] -= over));
        const first = order[0];
        const under = hs[first] / 2 - ys[first];
        if (under > 0) order.forEach((r) => (ys[r] += under));
        g.forEach((i, r) => place(i, colW * (c + 0.5), ys[r], colW - gap, rowH - 36));
      });
      // centre the whole diagram vertically
      const top = Math.min(...rects.map((r) => r.y));
      const bottom = Math.max(...rects.map((r) => r.y + r.h));
      const shift = (box.height - (bottom - top)) / 2 - top;
      rects.forEach((r) => (r.y += shift));
    } else if (mode === "rows") {
      // Rows as tall as their tallest card needs, shrunk evenly when they don't all fit.
      const GAP = 90;
      const need = groups.map((g) => Math.max(...g.map((i) => size(i, box.width / g.length - 40, 10000).h)));
      const room = box.height - GAP * (count - 1);
      const total = need.reduce((a, b) => a + b, 0);
      const k = Math.min(1, room / total);
      const heights = need.map((n) => n * k);
      const spare = box.height - heights.reduce((a, b) => a + b, 0) - GAP * (count - 1);
      const gap = GAP + (count > 1 ? Math.min(60, spare / (count - 1)) : 0);
      let y = (box.height - heights.reduce((a, b) => a + b, 0) - gap * (count - 1)) / 2;
      groups.forEach((g, r) => {
        const colW = box.width / g.length;
        g.forEach((i, c) => place(i, colW * (c + 0.5), y + heights[r] / 2, colW - 40, heights[r]));
        y += heights[r] + gap;
      });
    } else {
      const cols = Math.min(4, ids.length <= 4 ? ids.length : Math.ceil(ids.length / 2));
      const rows = Math.ceil(ids.length / cols);
      const cellW = box.width / cols;
      const cellH = box.height / rows;
      ids.forEach((_, i) => place(i, cellW * ((i % cols) + 0.5), cellH * (Math.floor(i / cols) + 0.5), cellW - 90, cellH - 70));
    }
    return rects;
  };

  const modes: ("cols" | "rows" | "grid")[] = [];
  if (count >= 2 && count <= 5 && widest <= 4) modes.push("cols");
  if (count >= 2 && count <= 3 && widest <= 6) modes.push("rows");
  if (!modes.length) modes.push("grid");
  if (!roomiest || modes.length === 1) return build(modes[0]);
  const area = (rs: Rect[]) => rs.reduce((sum, r) => sum + r.w * r.h, 0);
  return modes.map(build).reduce((best, rs) => (area(rs) > area(best) ? rs : best));
}

export const center = (r: Rect): Pt => ({ x: r.x + r.w / 2, y: r.y + r.h / 2 });

/** Point where the line from the centre of `r` towards `t` leaves `r`, plus a gap. */
export function exitPoint(r: Rect, t: Pt, gap: number): Pt {
  const c = center(r);
  const dx = t.x - c.x;
  const dy = t.y - c.y;
  const k = Math.min(dx ? r.w / 2 / Math.abs(dx) : Infinity, dy ? r.h / 2 / Math.abs(dy) : Infinity);
  const len = Math.hypot(dx, dy) || 1;
  return { x: c.x + dx * k + (dx / len) * gap, y: c.y + dy * k + (dy / len) * gap };
}

export const quad = (a: Pt, c: Pt, b: Pt, t: number): Pt => ({
  x: (1 - t) ** 2 * a.x + 2 * (1 - t) * t * c.x + t ** 2 * b.x,
  y: (1 - t) ** 2 * a.y + 2 * (1 - t) * t * c.y + t ** 2 * b.y,
});

/** Route an edge as a straight line, or a curve bent around any box it would cross. */
type Curve = { a: Pt; c: Pt; b: Pt };

export function route(ra: Rect, rb: Rect, others: Rect[], bounds?: { width: number; height: number }, avoid: Curve[] = []) {
  // points along the curves already drawn, so a new edge can go round them rather than across
  const taken = avoid.map((k) => Array.from({ length: 19 }, (_, i) => quad(k.a, k.c, k.b, (i + 1) / 20)));
  const ca = center(ra);
  const cb = center(rb);
  const len = Math.hypot(cb.x - ca.x, cb.y - ca.y) || 1;
  const n = { x: -(cb.y - ca.y) / len, y: (cb.x - ca.x) / len };
  const hits = (c: Pt) => {
    const a = exitPoint(ra, c, 8);
    const b = exitPoint(rb, c, 14);
    let n = 0;
    for (let i = 1; i < 20; i++) {
      const p = quad(a, c, b, i / 20);
      if (others.some((r) => p.x > r.x - 12 && p.x < r.x + r.w + 12 && p.y > r.y - 12 && p.y < r.y + r.h + 12)) n++;
      else if (bounds && (p.x < -20 || p.x > bounds.width + 20 || p.y < -20 || p.y > bounds.height + 20)) n++;
    }
    for (const pts of taken) {
      // a crossing costs less than going through a node, so it is only avoided when there's a clear way round
      for (let i = 3; i < 18; i++) {
        const p = quad(a, c, b, i / 20);
        if (pts.some((q) => Math.hypot(p.x - q.x, p.y - q.y) < 16)) {
          n += 0.5;
          break;
        }
      }
    }
    return n;
  };
  const mid = { x: (ca.x + cb.x) / 2, y: (ca.y + cb.y) / 2 };
  let c = mid;
  let fewest = Infinity;
  for (const off of [0, 120, -120, 220, -220, 320, -320, 440, -440]) {
    const cand = { x: mid.x + n.x * off, y: mid.y + n.y * off };
    const h = hits(cand);
    if (h < fewest) {
      fewest = h;
      c = cand;
    }
    if (!h) break;
  }
  const a = exitPoint(ra, c, 8);
  const b = exitPoint(rb, c, 14);
  const pts = Array.from({ length: 21 }, (_, i) => quad(a, c, b, i / 20));
  const length = pts.slice(1).reduce((s, p, i) => s + Math.hypot(p.x - pts[i].x, p.y - pts[i].y), 0);
  return { a, c, b, length, middle: quad(a, c, b, 0.5) };
}

/**
 * Route every edge (pairs of rect indexes), shortest first, each going round the nodes
 * and, where it can, round the edges already routed, so long edges don't cut across short ones.
 * Returned in the order given.
 */
export function routeAll(rects: Rect[], pairs: [number, number][], bounds?: { width: number; height: number }) {
  const dist = ([a, b]: [number, number]) => Math.hypot(center(rects[a]).x - center(rects[b]).x, center(rects[a]).y - center(rects[b]).y);
  const order = pairs.map((_, k) => k).sort((x, y) => dist(pairs[x]) - dist(pairs[y]) || x - y);
  const out: ReturnType<typeof route>[] = new Array(pairs.length);
  const done: Curve[] = [];
  for (const k of order) {
    const [a, b] = pairs[k];
    out[k] = route(rects[a], rects[b], rects.filter((_, i) => i !== a && i !== b), bounds, done);
    done.push(out[k]);
  }
  return out;
}

/** Width of an edge label as drawn (22 px bold, with padding and border). */
export const labelWidth = (text?: string) => (text ? Math.ceil(text.length * 11.6) + 30 : 0);

/**
 * Where to centre a label of width `lw` for a routed edge: beside the curve near its
 * middle if there is room, else on the curve itself (the label hides that bit of line),
 * moving along the curve before moving away from it, and never over a box or an
 * earlier label if that can be helped.
 */
export function labelSpot(
  r: ReturnType<typeof route>,
  lw: number,
  boxes: Rect[],
  bounds?: { width: number; height: number },
  curves: Curve[] = [],
): Pt {
  const inside = (p: Pt) => !bounds || (p.x - lw / 2 >= -20 && p.x + lw / 2 <= bounds.width + 20 && p.y - 20 >= -10 && p.y + 20 <= bounds.height + 10);
  // other edges' points: a label sitting on another edge reads as that edge's label
  const others = curves.filter((k) => k !== r).flatMap((k) => Array.from({ length: 21 }, (_, i) => quad(k.a, k.c, k.b, i / 20)));
  const onOther = (p: Pt) => others.some((q) => Math.abs(q.x - p.x) < lw / 2 + 4 && Math.abs(q.y - p.y) < 24);
  const free = (p: Pt) => inside(p) && !boxes.some((b) => p.x + lw / 2 > b.x - 4 && p.x - lw / 2 < b.x + b.w + 4 && p.y + 20 > b.y - 4 && p.y - 20 < b.y + b.h + 4);
  const at = (t: number, side: number, d: number): Pt => {
    const p = quad(r.a, r.c, r.b, t);
    const tx = 2 * (1 - t) * (r.c.x - r.a.x) + 2 * t * (r.b.x - r.c.x);
    const ty = 2 * (1 - t) * (r.c.y - r.a.y) + 2 * t * (r.b.y - r.c.y);
    const tl = Math.hypot(tx, ty) || 1;
    let nx = -ty / tl;
    let ny = tx / tl;
    if (ny > 0 || (ny === 0 && nx > 0)) [nx, ny] = [-nx, -ny]; // above, or left, first
    if (!side) return p;
    const off = Math.abs(nx) * (lw / 2) + Math.abs(ny) * 20 + 6 + d;
    return { x: p.x + nx * off * side, y: p.y + ny * off * side };
  };
  const tries: Pt[] = [];
  for (const t of [0.5, 0.4, 0.6, 0.3, 0.7, 0.22, 0.78]) {
    for (const d of [0, 10, 20]) tries.push(at(t, 1, d), at(t, -1, d));
    tries.push(at(t, 0, 0));
  }
  for (let d = 30; d <= 120; d += 10) tries.push(at(0.5, 1, d), at(0.5, -1, d));
  return tries.find((p) => free(p) && !onOther(p)) ?? tries.find(free) ?? at(0.5, 0, 0);
}

/** Arrow head at the end of a routed curve. */
export function arrowHead(r: ReturnType<typeof route>, size = 22) {
  const tl = Math.hypot(r.b.x - r.c.x, r.b.y - r.c.y) || 1;
  const ux = (r.b.x - r.c.x) / tl;
  const uy = (r.b.y - r.c.y) / tl;
  const { x, y } = r.b;
  const half = size / 2;
  return `${x},${y} ${x - ux * size - uy * half},${y - uy * size + ux * half} ${x - ux * size + uy * half},${y - uy * size - ux * half}`;
}

/** Keep the end of a long path ("…/url_safe.py") so the file name stays visible. */
export function shortPath(path: string, maxChars: number) {
  if (path.length <= maxChars) return path;
  const parts = path.replace(/\/$/, "").split("/");
  let out = parts.pop()! + (path.endsWith("/") ? "/" : "");
  while (parts.length && parts[parts.length - 1].length + out.length + 3 <= maxChars) out = `${parts.pop()}/${out}`;
  return `…/${out}`;
}

/** Font size (mono, about 0.6 em a character) at which `text` fits in `width`, from `max` down to 16. */
export const fitMono = (text: string, width: number, max = 22) =>
  Math.max(16, Math.min(max, Math.floor(width / (Math.max(1, text.length) * 0.6))));
