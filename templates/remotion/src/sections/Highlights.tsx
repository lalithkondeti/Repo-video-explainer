import React from "react";
import { useCurrentFrame } from "remotion";
import { appear, colors, stagger } from "../theme";
import type { Section } from "../types";

type Content = Extract<Section, { id: "highlights" }>["content"];

export const Highlights: React.FC<{ content: Content; frames: number }> = ({ content, frames }) => {
  const frame = useCurrentFrame();
  return (
    <div style={{ display: "flex", flexDirection: "column", justifyContent: "center", gap: 34, height: "100%" }}>
      {content.items.map((item, i) => (
        <div key={item} style={{ display: "flex", alignItems: "baseline", gap: 28, fontSize: 42, lineHeight: 1.3, ...appear(frame, stagger(i, content.items.length, frames)) }}>
          <span style={{ color: colors.accent, fontSize: 34 }}>{"◆"}</span>
          <span>{item}</span>
        </div>
      ))}
    </div>
  );
};
