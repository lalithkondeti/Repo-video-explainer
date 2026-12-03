import React from "react";
import { interpolate, useCurrentFrame } from "remotion";
import { appear, fonts, useLook } from "../theme";
import type { ArchEdge, ArchNode, Box, Section } from "../types";

type Content = Extract<Section, { id: "architecture" }>["content"];
type Rect = { x: number; y: number; w: number; h: number };

/** Longest-path layer of each node, ignoring edges that close a cycle. */
function layers(nodes: ArchNode[], edges: ArchEdge[]): number[] {
  const index = new Map(nodes.map((n, i) => [n.id, i]));
  const adj: number[][] = nodes.map(() => []);
  for (const e of edges) {
    const a = index.get(e.from);
    const b = index.get(e.to);
    if (a !== undefined && b !== undefined && a !== b) adj[a].push(b);
  }
  const state = nodes.map(() => 0);
  const dag: number[][] = nodes.map(() => []);
  const visit = (u: number) => {
    state[u] = 1;
    for (const v of adj[u]) {
      if (state[v] === 1) continue; // back edge
      dag[u].push(v);
      if (state[v] === 0) visit(v);
    }
    state[u] = 2;
  };
  nodes.forEach((_, i) => state[i] === 0 && visit(i));
  const layer = nodes.map(() => 0);
  for (let k = 0; k < nodes.length; k++) {
    dag.forEach((vs, u) => vs.forEach((v) => (layer[v] = Math.max(layer[v], layer[u] + 1))));
  }
  return layer;
}

/** Left-to-right columns by layer when that fits, else rows by layer, else a grid. */
function layout(nodes: ArchNode[], edges: ArchEdge[], box: Box): Rect[] {
  const layer = layers(nodes, edges);
  const count = Math.max(...layer) + 1;
  const groups: number[][] = Array.from({ length: count }, () => []);
  layer.forEach((l, i) => groups[l].push(i));
  const widest = Math.max(...groups.map((g) => g.length));
  const rects: Rect[] = new Array(nodes.length);
  const place = (i: number, cx: number, cy: number, w: number, h: number) => (rects[i] = { x: cx - w / 2, y: cy - h / 2, w, h });

  if (count >= 2 && count <= 5 && widest <= 4) {
    const colW = box.width / count;
    const gap = count === 5 ? 110 : 150;
    groups.forEach((g, c) => {
      const rowH = box.height / g.length;
      g.forEach((i, r) => place(i, colW * (c + 0.5), rowH * (r + 0.5), Math.min(380, colW - gap), Math.min(150, rowH - 36)));
    });
  } else if (count >= 2 && count <= 3 && widest <= 6) {
    const rowH = box.height / count;
    groups.forEach((g, r) => {
      const colW = box.width / g.length;
      g.forEach((i, c) => place(i, colW * (c + 0.5), rowH * (r + 0.5), Math.min(400, colW - 40), Math.min(150, rowH - 90)));
    });
  } else {
    const cols = Math.min(4, nodes.length);
    const rows = Math.ceil(nodes.length / cols);
    const cellW = box.width / cols;
    const cellH = box.height / rows;
    nodes.forEach((_, i) => place(i, cellW * ((i % cols) + 0.5), cellH * (Math.floor(i / cols) + 0.5), Math.min(400, cellW - 90), Math.min(150, cellH - 90)));
  }
  return rects;
}

type Pt = { x: number; y: number };
const center = (r: Rect): Pt => ({ x: r.x + r.w / 2, y: r.y + r.h / 2 });

/** Point where the line from the centre of `r` towards `t` leaves `r`, plus a gap. */
function exitPoint(r: Rect, t: Pt, gap: number): Pt {
  const c = center(r);
  const dx = t.x - c.x;
  const dy = t.y - c.y;
  const k = Math.min(dx ? r.w / 2 / Math.abs(dx) : Infinity, dy ? r.h / 2 / Math.abs(dy) : Infinity);
  const len = Math.hypot(dx, dy) || 1;
  return { x: c.x + dx * k + (dx / len) * gap, y: c.y + dy * k + (dy / len) * gap };
}

const quad = (a: Pt, c: Pt, b: Pt, t: number): Pt => ({
  x: (1 - t) ** 2 * a.x + 2 * (1 - t) * t * c.x + t ** 2 * b.x,
  y: (1 - t) ** 2 * a.y + 2 * (1 - t) * t * c.y + t ** 2 * b.y,
});

/** Route an edge as a straight line, or a curve bent around any node it would cross. */
function route(ra: Rect, rb: Rect, others: Rect[]) {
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

/** Keep the end of a long path ("…/url_safe.py") so the file name stays visible. */
function shortPath(path: string, maxChars: number) {
  if (path.length <= maxChars) return path;
  const parts = path.replace(/\/$/, "").split("/");
  let out = parts.pop()! + (path.endsWith("/") ? "/" : "");
  while (parts.length && parts[parts.length - 1].length + out.length + 3 <= maxChars) out = `${parts.pop()}/${out}`;
  return `…/${out}`;
}

export const Architecture: React.FC<{ content: Content; box: Box; frames: number }> = ({ content, box, frames }) => {
  const { colors, pick, tinted } = useLook();
  const frame = useCurrentFrame();
  const { nodes, edges } = content;
  const rects = layout(nodes, edges, box);
  const index = new Map(nodes.map((n, i) => [n.id, i]));
  const step = Math.min(30, (frames * 0.55) / nodes.length);
  const nodeStart = (i: number) => 6 + i * step;
  const placed: Rect[] = []; // edge labels already positioned, so later ones avoid them

  return (
    <div style={{ position: "relative", width: box.width, height: box.height }}>
      <svg width={box.width} height={box.height} style={{ position: "absolute", inset: 0, overflow: "visible" }}>
        {edges.map((e, k) => {
          const a = index.get(e.from)!;
          const b = index.get(e.to)!;
          const { a: p1, c, b: p2, length, middle } = route(rects[a], rects[b], rects.filter((_, i) => i !== a && i !== b));
          const start = Math.max(nodeStart(a), nodeStart(b)) + 10;
          const p = interpolate(frame, [start, start + 16], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
          const tl = Math.hypot(p2.x - c.x, p2.y - c.y) || 1;
          const ux = (p2.x - c.x) / tl;
          const uy = (p2.y - c.y) / tl;
          const head = `${p2.x},${p2.y} ${p2.x - ux * 22 - uy * 11},${p2.y - uy * 22 + ux * 11} ${p2.x - ux * 22 + uy * 11},${p2.y - uy * 22 - ux * 11}`;
          // place the label beside the line (upper side first), clear of every node and earlier label
          const lw = (e.label?.length ?? 0) * 11 + 28;
          let nx = -uy;
          let ny = ux;
          if (ny > 0 || (ny === 0 && nx > 0)) [nx, ny] = [-nx, -ny];
          const off = Math.abs(nx) * (lw / 2) + Math.abs(ny) * 20 + 6;
          const clear = (x: number, y: number) =>
            ![...rects, ...placed].some((r) => x + lw / 2 > r.x - 6 && x - lw / 2 < r.x + r.w + 6 && y + 18 > r.y - 6 && y - 18 < r.y + r.h + 6);
          const spot = [0, 40, 80, 120].flatMap((d) => [off + d, -(off + d)])
            .map((o) => ({ x: middle.x + nx * o, y: middle.y + ny * o }))
            .find((s) => clear(s.x, s.y)) ?? { x: middle.x + nx * off, y: middle.y + ny * off };
          const lx = spot.x;
          const ly = spot.y;
          if (e.label) placed.push({ x: lx - lw / 2, y: ly - 18, w: lw, h: 36 });
          return (
            <g key={k} opacity={p > 0 ? 1 : 0}>
              <path d={`M ${p1.x} ${p1.y} Q ${c.x} ${c.y} ${p2.x} ${p2.y}`} fill="none" stroke={pick(a)} strokeWidth={5} strokeDasharray={length} strokeDashoffset={length * (1 - p)} />
              <polygon points={head} fill={pick(a)} opacity={p > 0.9 ? 1 : 0} />
              {e.label ? (
                <foreignObject x={lx - 150} y={ly - 20} width={300} height={40} opacity={p}>
                  <div style={{ display: "flex", justifyContent: "center" }}>
                    <span style={{ fontSize: 22, lineHeight: "30px", color: colors.text, fontWeight: 600, background: colors.overlay, border: `2px solid ${pick(a)}`, padding: "0 12px", borderRadius: 8 }}>{e.label}</span>
                  </div>
                </foreignObject>
              ) : null}
            </g>
          );
        })}
      </svg>
      {nodes.map((n, i) => {
        const r = rects[i];
        const start = nodeStart(i);
        const active = frame >= start && frame < start + step + 10;
        return (
          <div
            key={n.id}
            style={{
              ...tinted(pick(i)),
              position: "absolute",
              left: r.x,
              top: r.y,
              width: r.w,
              height: r.h,
              display: "flex",
              flexDirection: "column",
              justifyContent: "center",
              alignItems: "center",
              textAlign: "center",
              padding: "8px 16px",
              boxSizing: "border-box",
              boxShadow: active ? `0 0 40px ${pick(i)}aa` : tinted(pick(i)).boxShadow,
              ...appear(frame, start),
            }}
          >
            <div style={{ fontSize: r.w < 260 ? 26 : 30, fontWeight: 800, lineHeight: 1.15 }}>{n.label}</div>
            {n.detail && r.h >= 110 ? <div style={{ fontSize: 21, color: colors.muted, marginTop: 6, lineHeight: 1.2 }}>{n.detail}</div> : null}
            {n.path ? (
              <div style={{ fontFamily: fonts.mono, fontSize: 18, color: pick(i), marginTop: 6, whiteSpace: "nowrap" }}>{shortPath(n.path, Math.floor((r.w - 32) / 11))}</div>
            ) : null}
          </div>
        );
      })}
    </div>
  );
};
