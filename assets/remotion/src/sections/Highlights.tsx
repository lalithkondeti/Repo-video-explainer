import React from "react";
import { useCurrentFrame } from "remotion";
import { appear, stagger, useLook } from "../theme";
import type { Section } from "../types";

type Content = Extract<Section, { id: "highlights" }>["content"];

export const Highlights: React.FC<{ content: Content; frames: number }> = ({ content, frames }) => {
  const { panel, pick } = useLook();
  const frame = useCurrentFrame();
  return (
    <div style={{ display: "flex", flexDirection: "column", justifyContent: "center", gap: 24, height: "100%" }}>
      {content.items.map((item, i) => (
        <div key={item} style={{ ...panel, display: "flex", alignItems: "center", gap: 28, fontSize: 40, lineHeight: 1.3, padding: "18px 30px", ...appear(frame, stagger(i, content.items.length, frames)) }}>
          <span style={{ width: 20, height: 20, borderRadius: 10, flexShrink: 0, background: pick(i), boxShadow: `0 0 18px ${pick(i)}` }} />
          <span>{item}</span>
        </div>
      ))}
    </div>
  );
};
