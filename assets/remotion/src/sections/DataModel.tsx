import React from "react";
import { interpolate, useCurrentFrame } from "remotion";
import { arrowHead, labelSpot, labelWidth, layout, routeAll, shortPath, fitMono, type Rect } from "../graph";
import { appear, fonts, useLook } from "../theme";
import { EdgeLabel } from "./Architecture";
import type { Box, Section } from "../types";

type Content = Extract<Section, { id: "data-model" }>["content"];

const clamp = { extrapolateLeft: "clamp", extrapolateRight: "clamp" } as const;
const HEAD = 80;
const ROW = 40;

/** Entities as cards (name, file, key fields), joined by their relations. */
export const DataModel: React.FC<{ content: Content; box: Box; frames: number }> = ({ content, box, frames }) => {
  const { colors, pick, tinted } = useLook();
  const frame = useCurrentFrame();
  const { entities, relations } = content;
  const rects = layout(entities.map((e) => e.id), relations, box, (i, w, h) => ({
    w: Math.min(430, w),
    h: Math.min(h, HEAD + ROW * entities[i].fields.length + 20),
  }), true);
  const index = new Map(entities.map((e, i) => [e.id, i]));
  const step = Math.min(36, (frames * 0.45) / entities.length);
  const start = (i: number) => 6 + i * step;
  const placed: Rect[] = [];
  const curves = routeAll(rects, relations.map((rel) => [index.get(rel.from)!, index.get(rel.to)!]), box);
  const routed = relations.map((rel, k) => {
    const a = index.get(rel.from)!;
    const b = index.get(rel.to)!;
    const r = curves[k];
    const lw = labelWidth(rel.label);
    const spot = rel.label ? labelSpot(r, lw, [...rects, ...placed], box, curves) : null;
    if (spot) placed.push({ x: spot.x - lw / 2, y: spot.y - 20, w: lw, h: 40 });
    const s = Math.max(start(a), start(b)) + 12;
    return { rel, a, r, spot, p: interpolate(frame, [s, s + 16], [0, 1], clamp) };
  });

  return (
    <div style={{ position: "relative", width: box.width, height: box.height }}>
      <svg width={box.width} height={box.height} style={{ position: "absolute", inset: 0, overflow: "visible" }}>
        {routed.map(({ a, r, p }, k) => (
          <g key={k} opacity={p > 0 ? 1 : 0}>
            <path d={`M ${r.a.x} ${r.a.y} Q ${r.c.x} ${r.c.y} ${r.b.x} ${r.b.y}`} fill="none" stroke={pick(a)} strokeWidth={4} strokeDasharray={r.length} strokeDashoffset={r.length * (1 - p)} />
            <polygon points={arrowHead(r, 20)} fill={pick(a)} opacity={p > 0.9 ? 1 : 0} />
          </g>
        ))}
      </svg>
      {entities.map((e, i) => {
        const r = rects[i];
        const rows = Math.max(0, Math.floor((r.h - HEAD - 16) / ROW));
        const cut = e.fields.length > rows;
        const shown = e.fields.slice(0, cut ? Math.max(0, rows - 1) : rows);
        return (
          <div key={e.id} style={{ ...tinted(pick(i)), position: "absolute", left: r.x, top: r.y, width: r.w, height: r.h, boxSizing: "border-box", padding: "12px 22px", overflow: "hidden", ...appear(frame, start(i)) }}>
            <div style={{ fontSize: 34, fontWeight: 800, lineHeight: 1.15 }}>{e.name}</div>
            {e.path ? (() => {
              const shown = shortPath(e.path, Math.floor((r.w - 44) / 13.2));
              return <div style={{ fontFamily: fonts.mono, fontSize: fitMono(shown, r.w - 44), color: pick(i), fontWeight: 700, whiteSpace: "nowrap", overflow: "hidden" }}>{shown}</div>;
            })() : null}
            <div style={{ marginTop: 10, borderTop: `2px solid ${colors.border}` }}>
              {shown.map((f) => (
                <div key={f.name} style={{ height: ROW, display: "flex", alignItems: "center", gap: 12, fontFamily: fonts.mono, fontSize: 25, whiteSpace: "nowrap", overflow: "hidden" }}>
                  <span style={{ width: 12, height: 12, borderRadius: 6, flexShrink: 0, background: f.key ? pick(i) : "transparent", border: `2px solid ${f.key ? pick(i) : colors.border}` }} />
                  <span style={{ fontWeight: f.key ? 800 : 500 }}>{f.name}</span>
                  {f.type ? <span style={{ color: colors.muted, overflow: "hidden", textOverflow: "ellipsis" }}>{f.type}</span> : null}
                </div>
              ))}
              {cut && rows > 0 ? (
                <div style={{ height: ROW, display: "flex", alignItems: "center", paddingLeft: 24, fontSize: 24, color: colors.muted }}>+{e.fields.length - shown.length} more</div>
              ) : null}
            </div>
          </div>
        );
      })}
      {routed.map(({ rel, a, spot, p }, k) => (spot ? <EdgeLabel key={k} text={rel.label!} at={spot} color={pick(a)} opacity={p} /> : null))}
    </div>
  );
};
