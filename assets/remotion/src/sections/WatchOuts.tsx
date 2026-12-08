import React from "react";
import { Spotlight } from "./Spotlight";
import type { Beat, Box, Section } from "../types";

type Content = Extract<Section, { id: "watch-outs" }>["content"];

/** Rough edges to know before changing the code: what can go wrong, the usual fix, and the lines that show it. */
export const WatchOuts: React.FC<{ content: Content; box: Box; frames: number; beats: Beat[] }> = ({ content, box, beats }) => (
  <Spotlight
    box={box}
    beats={beats}
    items={content.items.map((c) => ({
      title: c.issue,
      first: { label: "WHAT CAN GO WRONG", text: c.impact },
      second: c.fix ? { label: "FIX", text: c.fix } : undefined,
      code: c.code,
    }))}
  />
);
