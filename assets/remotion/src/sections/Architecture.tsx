import React from "react";
import { interpolate, useCurrentFrame } from "remotion";
import { arrowHead, labelSpot, labelWidth, layout, quad, route, shortPath, type Rect } from "../graph";
import { appear, fonts, useLook } from "../theme";
import type { Box, Section } from "../types";

type Content = Extract<Section, { id: "architecture" }>["content"];

const clamp = { extrapolateLeft: "clamp", extrapolateRight: "clamp" } as const;
/** Frames a packet takes to travel one edge once the diagram is built. */
const TRIP = 48;

export const Architecture: React.FC<{ content: Content; box: Box; frames: number }> = ({ content, box, frames }) => {
  const { colors, pick, tinted } = useLook();
  const frame = useCurrentFrame();
  const { nodes, edges } = content;
  // room between columns for the longest edge label, so labels sit beside their arrows
  const minGap = Math.max(0, ...edges.map((e) => labelWidth(e.label) + 36));
  const rects = layout(nodes.map((n) => n.id), edges, box, (_, w, h) => ({ w: Math.min(440, w), h: Math.min(180, h) }), false, minGap);
  const index = new Map(nodes.map((n, i) => [n.id, i]));
  const step = Math.min(30, (frames * 0.5) / nodes.length);
  const nodeStart = (i: number) => 6 + i * step;
  const built = nodeStart(nodes.length - 1) + 30;
  const placed: Rect[] = [];

  const routed = edges.map((e) => {
    const a = index.get(e.from)!;
    const b = index.get(e.to)!;
    const r = route(rects[a], rects[b], rects.filter((_, i) => i !== a && i !== b));
    const lw = labelWidth(e.label);
    const spot = e.label ? labelSpot(r, lw, [...rects, ...placed]) : null;
    if (spot) placed.push({ x: spot.x - lw / 2, y: spot.y - 20, w: lw, h: 40 });
    const start = Math.max(nodeStart(a), nodeStart(b)) + 10;
    return { e, a, b, r, spot, p: interpolate(frame, [start, start + 16], [0, 1], clamp) };
  });

  return (
    <div style={{ position: "relative", width: box.width, height: box.height }}>
      <svg width={box.width} height={box.height} style={{ position: "absolute", inset: 0, overflow: "visible" }}>
        {routed.map(({ a, r, p }, k) => {
          // after the build, data keeps flowing along every edge, one after another
          const t = frame - built - k * 9;
          const dot = t >= 0 ? quad(r.a, r.c, r.b, (t % TRIP) / TRIP) : null;
          return (
            <g key={k} opacity={p > 0 ? 1 : 0}>
              <path d={`M ${r.a.x} ${r.a.y} Q ${r.c.x} ${r.c.y} ${r.b.x} ${r.b.y}`} fill="none" stroke={pick(a)} strokeWidth={5} strokeDasharray={r.length} strokeDashoffset={r.length * (1 - p)} />
              <polygon points={arrowHead(r)} fill={pick(a)} opacity={p > 0.9 ? 1 : 0} />
              {dot ? <circle cx={dot.x} cy={dot.y} r={11} fill={pick(a)} stroke={colors.surface} strokeWidth={3} style={{ filter: `drop-shadow(0 0 10px ${pick(a)})` }} /> : null}
            </g>
          );
        })}
      </svg>
      {nodes.map((n, i) => {
        const r = rects[i];
        const start = nodeStart(i);
        const active = frame >= start && frame < start + step + 10;
        const narrow = r.w < 320;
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
            <div style={{ fontSize: narrow ? 32 : 36, fontWeight: 800, lineHeight: 1.12 }}>{n.label}</div>
            {n.detail && r.h >= 130 ? <div style={{ fontSize: 25, color: colors.muted, marginTop: 6, lineHeight: 1.2 }}>{n.detail}</div> : null}
            {n.path && r.h >= 160 ? (
              <div style={{ fontFamily: fonts.mono, fontSize: 22, color: pick(i), marginTop: 6, whiteSpace: "nowrap", fontWeight: 700 }}>{shortPath(n.path, Math.floor((r.w - 32) / 13.2))}</div>
            ) : null}
          </div>
        );
      })}
      {routed.map(({ e, a, spot, p }, k) => (spot ? <EdgeLabel key={k} text={e.label!} at={spot} color={pick(a)} opacity={p} /> : null))}
    </div>
  );
};

/** An edge label, drawn above the nodes so nothing can hide it. */
export const EdgeLabel: React.FC<{ text: string; at: { x: number; y: number }; color: string; opacity: number }> = ({ text, at, color, opacity }) => {
  const { colors } = useLook();
  return (
    <div style={{ position: "absolute", left: at.x - 200, top: at.y - 20, width: 400, height: 40, display: "flex", justifyContent: "center", alignItems: "center", opacity }}>
      <span style={{ fontSize: 22, lineHeight: "32px", color: colors.text, fontWeight: 700, background: colors.overlay, border: `2px solid ${color}`, padding: "0 12px", borderRadius: 8, whiteSpace: "nowrap" }}>{text}</span>
    </div>
  );
};
