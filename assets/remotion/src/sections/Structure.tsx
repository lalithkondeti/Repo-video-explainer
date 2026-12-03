import React from "react";
import { useCurrentFrame } from "remotion";
import { appear, fonts, stagger, useLook } from "../theme";
import type { Box, Section } from "../types";

type Content = Extract<Section, { id: "structure" }>["content"];

export const Structure: React.FC<{ content: Content; box: Box; frames: number }> = ({ content, box, frames }) => {
  const { colors, pick } = useLook();
  const frame = useCurrentFrame();
  const n = content.entries.length;
  const rowH = Math.min(84, box.height / n);
  return (
    <div style={{ display: "flex", flexDirection: "column", justifyContent: "center", height: "100%" }}>
      {content.entries.map((e, i) => {
        // indent under listed parent folders and show the path relative to the nearest one
        const parents = content.entries.filter((o) => o.path.endsWith("/") && o.path !== e.path && e.path.startsWith(o.path));
        const depth = parents.length;
        const parent = parents.reduce((p, o) => (o.path.length > p.length ? o.path : p), "");
        const isDir = e.path.endsWith("/");
        return (
          <div key={e.path} style={{ display: "flex", alignItems: "center", height: rowH, borderBottom: `1px solid ${colors.border}`, ...appear(frame, stagger(i, n, frames)) }}>
            <div style={{ width: 760, paddingLeft: depth * 40, fontFamily: fonts.mono, fontSize: 32, color: isDir ? pick(depth) : colors.text, fontWeight: isDir ? 700 : 400, whiteSpace: "nowrap", overflow: "hidden", textOverflow: "ellipsis" }}>
              {isDir ? "▸ " : "  "}
              {e.path.slice(parent.length)}
            </div>
            <div style={{ flex: 1, fontSize: 30, color: colors.muted }}>{e.description}</div>
          </div>
        );
      })}
    </div>
  );
};
