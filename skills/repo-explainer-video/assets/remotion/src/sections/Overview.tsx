import React from "react";
import { useCurrentFrame } from "remotion";
import { appear, stagger, useLook } from "../theme";
import type { Section, Storyboard } from "../types";

type Content = Extract<Section, { id: "overview" }>["content"];

export const Overview: React.FC<{ content: Content; repo: Storyboard["repo"]; frames: number }> = ({ content, repo, frames }) => {
  const { colors, pick, tinted, panel } = useLook();
  const frame = useCurrentFrame();
  const facts = content.facts ?? [];
  const items = 5 + facts.length;
  const at = (i: number) => appear(frame, stagger(i, items, frames, 0.5));
  const card = (label: string, text: string, i: number) => (
    <div style={{ ...tinted(pick(i - 3)), flex: 1, padding: "26px 34px", ...at(i) }}>
      <div style={{ fontSize: 25, letterSpacing: 3, textTransform: "uppercase", color: pick(i - 3), fontWeight: 800 }}>{label}</div>
      <div style={{ fontSize: 34, lineHeight: 1.3, marginTop: 12 }}>{text}</div>
    </div>
  );
  return (
    <div style={{ display: "flex", flexDirection: "column", justifyContent: "center", height: "100%" }}>
      <div style={{ fontSize: facts.length ? 92 : 104, fontWeight: 800, letterSpacing: -2, lineHeight: 1.05, ...at(0) }}>{repo.name}</div>
      <div style={{ fontSize: 44, fontWeight: 700, color: colors.accent, marginTop: 8, ...at(1) }}>{repo.tagline}</div>
      <div style={{ fontSize: 38, lineHeight: 1.35, marginTop: facts.length ? 26 : 38, maxWidth: 1560, ...at(2) }}>{content.summary}</div>
      <div style={{ display: "flex", gap: 32, marginTop: facts.length ? 30 : 44 }}>
        {card("Problem", content.problem, 3)}
        {card("Built for", content.audience, 4)}
      </div>
      {facts.length ? (
        <div style={{ display: "flex", gap: 28, marginTop: 28 }}>
          {facts.map((f, i) => (
            <div key={i} style={{ ...panel, flex: 1, padding: "14px 28px", display: "flex", alignItems: "baseline", gap: 16, ...at(5 + i) }}>
              <span style={{ fontSize: 50, fontWeight: 800, color: pick(i) }}>{f.value}</span>
              <span style={{ fontSize: 28, color: colors.muted, fontWeight: 600 }}>{f.label}</span>
            </div>
          ))}
        </div>
      ) : null}
    </div>
  );
};
