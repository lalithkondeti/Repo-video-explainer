import React from "react";
import { useCurrentFrame } from "remotion";
import { appear, stagger, useLook } from "../theme";
import type { Section, Storyboard } from "../types";

type Content = Extract<Section, { id: "overview" }>["content"];

export const Overview: React.FC<{ content: Content; repo: Storyboard["repo"]; frames: number }> = ({ content, repo, frames }) => {
  const { colors, pick, tinted } = useLook();
  const frame = useCurrentFrame();
  const at = (i: number) => appear(frame, stagger(i, 5, frames, 0.5));
  const card = (label: string, text: string, i: number) => (
    <div style={{ ...tinted(pick(i - 3)), flex: 1, padding: "30px 36px", ...at(i) }}>
      <div style={{ fontSize: 24, letterSpacing: 3, textTransform: "uppercase", color: pick(i - 3), fontWeight: 800 }}>{label}</div>
      <div style={{ fontSize: 34, lineHeight: 1.35, marginTop: 14 }}>{text}</div>
    </div>
  );
  return (
    <div style={{ display: "flex", flexDirection: "column", justifyContent: "center", height: "100%" }}>
      <div style={{ fontSize: 100, fontWeight: 800, letterSpacing: -2, ...at(0) }}>{repo.name}</div>
      <div style={{ fontSize: 44, fontWeight: 600, color: colors.accent, marginTop: 6, ...at(1) }}>{repo.tagline}</div>
      <div style={{ fontSize: 38, lineHeight: 1.4, marginTop: 40, maxWidth: 1500, ...at(2) }}>{content.summary}</div>
      <div style={{ display: "flex", gap: 32, marginTop: 48 }}>
        {card("Problem", content.problem, 3)}
        {card("Built for", content.audience, 4)}
      </div>
    </div>
  );
};
