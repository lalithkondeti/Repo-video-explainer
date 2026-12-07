import React from "react";
import { interpolate, useCurrentFrame } from "remotion";
import { itemStarts } from "../timing";
import { appear, fonts, useLook } from "../theme";
import type { Beat, Box, Section, Storyboard } from "../types";

type Content = Extract<Section, { id: "recap" }>["content"];

const clamp = { extrapolateLeft: "clamp", extrapolateRight: "clamp" } as const;

/**
 * When each point appears: with more sentences than points, point i comes with sentence i
 * (the sentences after the points belong to the closing card); otherwise as in other lists.
 */
export function pointStarts(points: number, beats: Beat[]) {
  const starts = beats.length > points ? beats.slice(0, points).map((b) => b.from) : itemStarts(points, beats);
  return starts.map((s, i) => (i === 0 ? Math.min(s, 6) : s));
}

/**
 * When the closing card appears: with a narration sentence beyond one per point, on that
 * sentence; otherwise for the last 3 s, and never before the last point has had 1.5 s.
 * Keep in sync with recap_close() in scripts/render.py.
 */
export function closingStart(points: number, beats: Beat[], frames: number) {
  if (beats.length > points) return beats[points].from;
  const last = itemStarts(points, beats)[points - 1] ?? 0;
  return Math.max(last + 45, frames - 90);
}

/** What to remember, one point per narration sentence, then a closing card with the repo's name. */
export const Recap: React.FC<{ content: Content; repo: Storyboard["repo"]; box: Box; frames: number; beats: Beat[] }> = ({ content, repo, box, frames, beats }) => {
  const { colors, pick, panel } = useLook();
  const frame = useCurrentFrame();
  const n = content.points.length;
  const starts = pointStarts(n, beats);
  const close = closingStart(n, beats, frames);
  const out = interpolate(frame, [close - 8, close + 4], [1, 0], clamp);
  const rowH = Math.min(150, (box.height - 20) / n);
  return (
    <div style={{ position: "relative", height: box.height }}>
      <div style={{ position: "absolute", inset: 0, display: "flex", flexDirection: "column", justifyContent: "center", gap: 22, opacity: out }}>
        {content.points.map((p, i) => (
          <div
            key={i}
            style={{
              ...panel,
              minHeight: rowH - 22,
              boxSizing: "border-box",
              display: "flex",
              alignItems: "center",
              gap: 32,
              padding: "16px 34px",
              ...appear(frame, starts[i]),
            }}
          >
            <span style={{ width: 64, height: 64, borderRadius: 32, flexShrink: 0, display: "flex", alignItems: "center", justifyContent: "center", fontSize: 34, fontWeight: 800, background: pick(i), color: colors.onAccent }}>
              {i + 1}
            </span>
            <span style={{ fontSize: 42, fontWeight: 700, lineHeight: 1.25 }}>{p}</span>
          </div>
        ))}
      </div>
      {frame >= close - 8 ? (
        <div style={{ position: "absolute", inset: 0, display: "flex", flexDirection: "column", justifyContent: "center", ...appear(frame, close) }}>
          <div style={{ fontSize: 120, fontWeight: 800, letterSpacing: -2, lineHeight: 1.05 }}>{repo.name}</div>
          <div style={{ fontSize: 46, fontWeight: 700, color: colors.accent, marginTop: 14 }}>{repo.tagline}</div>
          <div style={{ height: 10, width: interpolate(frame, [close, close + 20], [0, 360], clamp), borderRadius: 5, marginTop: 36, background: `linear-gradient(90deg, ${pick(0)}, ${pick(1)}, ${pick(2)})` }} />
          {content.next ? <div style={{ fontSize: 40, lineHeight: 1.35, marginTop: 36, maxWidth: 1500 }}>{content.next}</div> : null}
          {content.link ? (
            <div style={{ marginTop: 30 }}>
              <span style={{ ...panel, display: "inline-block", fontFamily: fonts.mono, fontSize: 32, fontWeight: 700, color: pick(0), padding: "12px 26px" }}>{content.link.replace(/^https:\/\//, "")}</span>
            </div>
          ) : null}
        </div>
      ) : null}
    </div>
  );
};
