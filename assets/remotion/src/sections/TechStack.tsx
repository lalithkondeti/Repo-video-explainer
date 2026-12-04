import React from "react";
import { useCurrentFrame } from "remotion";
import { appear, stagger, useLook } from "../theme";
import type { Section } from "../types";

type Content = Extract<Section, { id: "tech-stack" }>["content"];

export const TechStack: React.FC<{ content: Content; frames: number }> = ({ content, frames }) => {
  const { panel, pick } = useLook();
  const frame = useCurrentFrame();
  const count = content.groups.reduce((n, g) => n + g.items.length + 1, 0);
  let k = 0;
  return (
    <div style={{ display: "grid", gridTemplateColumns: `repeat(${content.groups.length}, 1fr)`, gap: 40, height: "100%", alignContent: "center" }}>
      {content.groups.map((group, g) => (
        <div key={group.label}>
          <div style={{ fontSize: 26, letterSpacing: 3, textTransform: "uppercase", color: pick(g), fontWeight: 800, marginBottom: 22, ...appear(frame, stagger(k++, count, frames)) }}>
            {group.label}
          </div>
          {group.items.map((item) => (
            <div key={item} style={{ ...panel, borderLeft: `8px solid ${pick(g)}`, fontSize: 34, fontWeight: 600, padding: "18px 26px", marginBottom: 16, ...appear(frame, stagger(k++, count, frames)) }}>
              {item}
            </div>
          ))}
        </div>
      ))}
    </div>
  );
};
