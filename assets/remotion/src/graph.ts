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
 * `size(i, w, h)` returns the box of node i given the room it has.
 */
export function layout(
  ids: string[],
  edges: Edge[],
  box: Box,
  size: (i: number, w: number, h: number) => { w: number; h: number },
  roomiest = false,
): Rect[] {
  const layer = layers(ids, edges);
  const count = Math.max(...layer) + 1;
  const groups: number[][] = Array.from({ length: count }, () => []);
  layer.forEach((l, i) => groups[l].push(i));
  const widest = Math.max(...groups.map((g) => g.length));

  const build = (mode: "cols" | "rows" | "grid"): Rect[] => {
    const rects: Rect[] = new Array(ids.length);
    const place = (i: number, cx: number, cy: number, roomW: number, roomH: number) => {
      const { w, h } = size(i, roomW, roomH);
      rects[i] = { x: cx - w / 2, y: cy - h / 2, w, h };
    };
    if (mode === "cols") {
      const colW = box.width / count;
      const gap = count >= 4 ? 100 : 150;
      groups.forEach((g, c) => {
        const rowH = box.height / g.length;
        g.forEach((i, r) => place(i, colW * (c + 0.5), rowH * (r + 0.5), colW - gap, rowH - 36));
      });
    } else if (mode === "rows") {
      const rowH = box.height / count;
      groups.forEach((g, r) => {
        const colW = box.width / g.length;
        g.forEach((i, c) => place(i, colW * (c + 0.5), rowH * (r + 0.5), colW - 40, rowH - 90));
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
export function route(ra: Rect, rb: Rect, others: Rect[]) {
  const ca = center(ra);
  const cb = center(rb);
  const len = Math.hypot(cb.x - ca.x, cb.y - ca.y) || 1;
  const n = { x: -(cb.y - ca.y) / len, y: (cb.x - ca.x) / len };
  const hits = (c: Pt) => {
    const a = exitPoint(ra, c, 8);
    const b = exitPoint(rb, c, 14);
    for (let i = 1; i < 20; i++) {
      const p = quad(a, c, b, i / 20);
      if (others.some((r) => p.x > r.x - 12 && p.x < r.x + r.w + 12 && p.y > r.y - 12 && p.y < r.y + r.h + 12)) return true;
    }
    return false;
  };
  const mid = { x: (ca.x + cb.x) / 2, y: (ca.y + cb.y) / 2 };
  let c = mid;
  for (const off of [0, 150, -150, 280, -280]) {
    const cand = { x: mid.x + n.x * off, y: mid.y + n.y * off };
    if (!hits(cand)) {
      c = cand;
      break;
    }
  }
  const a = exitPoint(ra, c, 8);
  const b = exitPoint(rb, c, 14);
  const pts = Array.from({ length: 21 }, (_, i) => quad(a, c, b, i / 20));
  const length = pts.slice(1).reduce((s, p, i) => s + Math.hypot(p.x - pts[i].x, p.y - pts[i].y), 0);
  return { a, c, b, length, middle: quad(a, c, b, 0.5) };
}

/** Where to put a label of width `lw` beside the curve's middle, clear of every box and earlier label. */
export function labelSpot(r: ReturnType<typeof route>, lw: number, boxes: Rect[]): Pt {
  const tl = Math.hypot(r.b.x - r.c.x, r.b.y - r.c.y) || 1;
  const ux = (r.b.x - r.c.x) / tl;
  const uy = (r.b.y - r.c.y) / tl;
  let nx = -uy;
  let ny = ux;
  if (ny > 0 || (ny === 0 && nx > 0)) [nx, ny] = [-nx, -ny];
  const off = Math.abs(nx) * (lw / 2) + Math.abs(ny) * 22 + 6;
  const clear = (x: number, y: number) => !boxes.some((b) => x + lw / 2 > b.x - 6 && x - lw / 2 < b.x + b.w + 6 && y + 20 > b.y - 6 && y - 20 < b.y + b.h + 6);
  return (
    [0, 40, 80, 120].flatMap((d) => [off + d, -(off + d)])
      .map((o) => ({ x: r.middle.x + nx * o, y: r.middle.y + ny * o }))
      .find((s) => clear(s.x, s.y)) ?? { x: r.middle.x + nx * off, y: r.middle.y + ny * off }
  );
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
