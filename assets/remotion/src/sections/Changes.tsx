import React from "react";
import { useCurrentFrame } from "remotion";
import { activeIndex, itemStarts } from "../timing";
import { appear, fonts, useLook } from "../theme";
import type { Beat, Box, Section } from "../types";

type Content = Extract<Section, { id: "changes" }>["content"];

/** "To do this, open that": where a newcomer starts for the changes they're most likely to make. */
export const Changes: React.FC<{ content: Content; box: Box; frames: number; beats: Beat[] }> = ({ content, box, beats }) => {
  const { colors, pick, panel } = useLook();
  const frame = useCurrentFrame();
  const n = content.items.length;
  const starts = itemStarts(n, beats).map((s, i) => (i === 0 ? Math.min(s, 6) : s));
  const active = activeIndex(frame, starts);
  const rowH = Math.min(150, (box.height - 20) / n);
  return (
    <div style={{ display: "flex", flexDirection: "column", justifyContent: "center", gap: 18, height: "100%" }}>
      {content.items.map((item, i) => {
        const on = i === active;
        return (
          <div
            key={i}
            style={{
              ...panel,
              minHeight: rowH - 18,
              boxSizing: "border-box",
              display: "flex",
              alignItems: "center",
              gap: 36,
              padding: "14px 34px",
              borderLeft: `10px solid ${pick(i)}`,
              boxShadow: on ? `0 0 30px ${pick(i)}55` : panel.boxShadow,
              ...appear(frame, starts[i]),
            }}
          >
            <div style={{ width: 640, fontSize: 36, fontWeight: 800, lineHeight: 1.2 }}>{item.goal}</div>
            <div style={{ flex: 1, minWidth: 0 }}>
              <div style={{ fontFamily: fonts.mono, fontSize: 30, fontWeight: 700, color: pick(i), whiteSpace: "nowrap", overflow: "hidden", textOverflow: "ellipsis" }}>{item.path}</div>
              {item.hint ? <div style={{ fontSize: 27, color: colors.muted, marginTop: 6, lineHeight: 1.25 }}>{item.hint}</div> : null}
            </div>
          </div>
        );
      })}
    </div>
  );
};
