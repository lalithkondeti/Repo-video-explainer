import React from "react";
import { useCurrentFrame } from "remotion";
import { appear, colors, panel, stagger } from "../theme";
import type { Section } from "../types";

type Content = Extract<Section, { id: "key-concepts" }>["content"];

export const KeyConcepts: React.FC<{ content: Content; frames: number }> = ({ content, frames }) => {
  const frame = useCurrentFrame();
  const n = content.concepts.length;
  return (
    <div style={{ display: "grid", gridTemplateColumns: n > 2 ? "1fr 1fr" : "1fr", gap: 32, height: "100%", alignContent: "center" }}>
      {content.concepts.map((c, i) => (
        <div key={c.term} style={{ ...panel, padding: "30px 36px", ...appear(frame, stagger(i, n, frames)) }}>
          <div style={{ fontSize: 38, fontWeight: 800, color: colors.accent }}>{c.term}</div>
          <div style={{ fontSize: 32, lineHeight: 1.35, marginTop: 12 }}>{c.definition}</div>
        </div>
      ))}
    </div>
  );
};
