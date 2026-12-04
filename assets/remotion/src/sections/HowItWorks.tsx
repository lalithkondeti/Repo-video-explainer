import React from "react";
import { interpolate, useCurrentFrame } from "remotion";
import { appear, fonts, useLook } from "../theme";
import type { Box, Section } from "../types";

type Content = Extract<Section, { id: "how-it-works" }>["content"];

export const HowItWorks: React.FC<{ content: Content; box: Box; frames: number }> = ({ content, box, frames }) => {
  const { colors, panel, pick } = useLook();
  const frame = useCurrentFrame();
  const n = content.steps.length;
  const step = (frames * 0.8) / n; // steps are traced at the pace of the narration
  const start = (i: number) => 10 + i * step;
  const header = 70;
  const rowH = Math.min(130, (box.height - header) / n);
  const circle = Math.min(64, rowH - 30);

  return (
    <div style={{ height: "100%" }}>
      <div style={{ fontSize: 32, color: colors.muted, height: header, ...appear(frame, 0) }}>
        Tracing: <span style={{ color: colors.text, fontWeight: 700 }}>{content.flow}</span>
      </div>
      <div style={{ position: "relative" }}>
        {content.steps.map((s, i) => {
          const active = frame >= start(i) && (i === n - 1 || frame < start(i + 1));
          const line = i < n - 1 ? interpolate(frame, [start(i) + 8, start(i + 1)], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" }) : 0;
          return (
            <div key={i} style={{ position: "relative", height: rowH, display: "flex", alignItems: "center", gap: 32, ...appear(frame, start(i)) }}>
              {i < n - 1 ? (
                <div style={{ position: "absolute", left: circle / 2 - 2, top: rowH / 2 + circle / 2, width: 4, height: (rowH - circle) * line, background: `linear-gradient(${pick(i)}, ${pick(i + 1)})` }} />
              ) : null}
              <div
                style={{
                  width: circle,
                  height: circle,
                  flexShrink: 0,
                  borderRadius: circle / 2,
                  display: "flex",
                  alignItems: "center",
                  justifyContent: "center",
                  fontSize: circle * 0.45,
                  fontWeight: 800,
                  color: active ? colors.onAccent : colors.text,
                  background: active ? pick(i) : colors.surface,
                  border: `3px solid ${pick(i)}`,
                  boxShadow: active ? `0 0 28px ${pick(i)}` : "none",
                }}
              >
                {i + 1}
              </div>
              <div style={{ ...panel, flex: 1, padding: "12px 28px", borderColor: active ? pick(i) : colors.border, boxShadow: active ? `0 0 30px ${pick(i)}66` : panel.boxShadow, display: "flex", alignItems: "baseline", gap: 24, flexWrap: "wrap" }}>
                <span style={{ fontSize: 34, fontWeight: 700 }}>{s.label}</span>
                {s.detail ? <span style={{ fontSize: 26, color: colors.muted }}>{s.detail}</span> : null}
                {s.path ? <span style={{ fontFamily: fonts.mono, fontSize: 22, color: pick(i) }}>{s.path}</span> : null}
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
};
