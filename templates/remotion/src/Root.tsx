import React from "react";
import { Composition } from "remotion";
import { Video } from "./Video";
import { FPS, HEIGHT, WIDTH, toFrames } from "./theme";
import type { Storyboard } from "./types";

// Only used when no --props file is given (e.g. `npx remotion studio`).
const placeholder: Storyboard = {
  version: 1,
  repo: { name: "example", tagline: "Render with scripts/render.py" },
  settings: { targetSeconds: 10 },
  sections: [
    {
      id: "overview",
      title: "Overview",
      durationSeconds: 10,
      narration: "This is a placeholder. Pass a storyboard to see a real video.",
      content: { summary: "Placeholder storyboard.", problem: "No storyboard was passed in.", audience: "Template developers" },
    },
  ],
};

export const Root: React.FC = () => (
  <Composition
    id="RepoExplainer"
    component={Video}
    width={WIDTH}
    height={HEIGHT}
    fps={FPS}
    durationInFrames={toFrames(10)}
    defaultProps={placeholder}
    calculateMetadata={({ props }) => ({
      durationInFrames: props.sections.reduce((n, s) => n + toFrames(s.durationSeconds), 0),
    })}
  />
);
