import React from "react";
import { interpolate, useCurrentFrame } from "remotion";
import { appear, fonts, stagger, useLook } from "../theme";
import type { Section } from "../types";

type Content = Extract<Section, { id: "get-started" }>["content"];

export const GetStarted: React.FC<{ content: Content; frames: number }> = ({ content, frames }) => {
  const { colors, panel, pick } = useLook();
  const frame = useCurrentFrame();
  const groups = (["install", "run", "test"] as const).filter((k) => content[k]?.length);
  const lines = groups.flatMap((k) => [{ comment: true, text: `# ${k}` }, ...(content[k] ?? []).map((c) => ({ comment: false, text: c }))]);
  const n = lines.length + (content.contribute ? 1 : 0);
  return (
    <div style={{ display: "flex", flexDirection: "column", justifyContent: "center", height: "100%", gap: 36 }}>
      <div style={{ ...panel, background: colors.terminal, overflow: "hidden", ...appear(frame, 0) }}>
        <div style={{ display: "flex", gap: 12, padding: "16px 22px", borderBottom: `2px solid ${colors.border}` }}>
          {["#ff5f57", "#febc2e", "#28c840"].map((c) => (
            <div key={c} style={{ width: 18, height: 18, borderRadius: 9, background: c }} />
          ))}
        </div>
        <div style={{ padding: "26px 36px", fontFamily: fonts.mono, fontSize: 34, lineHeight: 1.6 }}>
          {lines.map((line, i) => {
            const start = stagger(i, n, frames, 0.6);
            const chars = Math.round(interpolate(frame, [start, start + 14], [0, line.text.length], { extrapolateLeft: "clamp", extrapolateRight: "clamp" }));
            return (
              <div key={i} style={{ color: line.comment ? colors.muted : colors.text, whiteSpace: "pre", marginTop: line.comment && i > 0 ? 14 : 0, opacity: frame >= start ? 1 : 0 }}>
                {line.comment ? null : <span style={{ color: pick(3), fontWeight: 700 }}>$ </span>}
                {line.text.slice(0, chars)}
              </div>
            );
          })}
        </div>
      </div>
      {content.contribute ? (
        <div style={{ fontSize: 34, lineHeight: 1.35, ...appear(frame, stagger(n - 1, n, frames, 0.6)) }}>
          <span style={{ color: colors.accent, fontWeight: 700 }}>Contribute: </span>
          {content.contribute}
        </div>
      ) : null}
    </div>
  );
};
