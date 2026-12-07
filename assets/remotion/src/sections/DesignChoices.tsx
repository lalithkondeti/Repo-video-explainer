import React from "react";
import { Spotlight } from "./Spotlight";
import type { Beat, Box, Section } from "../types";

type Content = Extract<Section, { id: "design-choices" }>["content"];

/** One decision at a time, big: what the team chose, why, what it costs, and the code where it shows. */
export const DesignChoices: React.FC<{ content: Content; box: Box; frames: number; beats: Beat[] }> = ({ content, box, beats }) => (
  <Spotlight
    box={box}
    beats={beats}
    items={content.choices.map((c) => ({
      title: c.choice,
      first: { label: "WHY", text: c.why },
      second: c.tradeoff ? { label: "TRADE-OFF", text: c.tradeoff } : undefined,
      code: c.code,
    }))}
  />
);
