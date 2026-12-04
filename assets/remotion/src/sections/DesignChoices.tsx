import React from "react";
import { useCurrentFrame } from "remotion";
import { activeIndex, itemStarts } from "../timing";
import { appear, useLook } from "../theme";
import type { Beat, Box, Section } from "../types";

type Content = Extract<Section, { id: "design-choices" }>["content"];

/** One decision at a time, big: what the team chose, why, and what it costs. The list on the left keeps the place. */
export const DesignChoices: React.FC<{ content: Content; box: Box; frames: number; beats: Beat[] }> = ({ content, box, beats }) => {
  const { colors, pick, panel, tinted } = useLook();
  const frame = useCurrentFrame();
  const { choices } = content;
  const n = choices.length;
  const starts = itemStarts(n, beats).map((s, i) => (i === 0 ? Math.min(s, 6) : s));
  const active = activeIndex(frame, starts);
  const c = choices[active];
  const listW = 560;
  const label = (text: string, color: string) => (
    <div style={{ fontSize: 24, letterSpacing: 3, fontWeight: 800, color, marginBottom: 8 }}>{text}</div>
  );

  return (
    <div style={{ display: "flex", gap: 44, height: box.height, alignItems: "center" }}>
      <div style={{ width: listW, display: "flex", flexDirection: "column", gap: 16 }}>
        {choices.map((x, i) => {
          const on = i === active;
          return (
            <div
              key={i}
              style={{
                ...panel,
                padding: "16px 22px",
                display: "flex",
                gap: 18,
                alignItems: "center",
                fontSize: 30,
                fontWeight: on ? 800 : 600,
                color: on ? colors.text : colors.muted,
                borderColor: on ? pick(i) : colors.border,
                boxShadow: on ? `0 0 26px ${pick(i)}55` : panel.boxShadow,
                ...appear(frame, Math.min(starts[i], 6 + i * 6)),
              }}
            >
              <span style={{ width: 44, height: 44, borderRadius: 22, flexShrink: 0, display: "flex", alignItems: "center", justifyContent: "center", fontSize: 24, fontWeight: 800, background: i <= active ? pick(i) : "transparent", color: i <= active ? colors.onAccent : colors.muted, border: `3px solid ${pick(i)}` }}>
                {i + 1}
              </span>
              <span style={{ lineHeight: 1.2 }}>{x.choice}</span>
            </div>
          );
        })}
      </div>
      <div key={active} style={{ ...tinted(pick(active)), flex: 1, padding: "40px 48px", display: "flex", flexDirection: "column", gap: 30, ...appear(frame, starts[active]) }}>
        <div style={{ fontSize: 48, fontWeight: 800, lineHeight: 1.15 }}>{c.choice}</div>
        <div>
          {label("WHY", pick(active))}
          <div style={{ fontSize: 36, lineHeight: 1.35 }}>{c.why}</div>
        </div>
        {c.tradeoff ? (
          <div>
            {label("TRADE-OFF", colors.muted)}
            <div style={{ fontSize: 32, lineHeight: 1.35, color: colors.muted }}>{c.tradeoff}</div>
          </div>
        ) : null}
      </div>
    </div>
  );
};
