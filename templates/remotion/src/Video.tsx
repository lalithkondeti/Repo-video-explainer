import React from "react";
import { AbsoluteFill, Series } from "remotion";
import { SectionFrame } from "./SectionFrame";
import { colors, fonts, toFrames } from "./theme";
import type { Storyboard } from "./types";

export const Video: React.FC<Storyboard> = ({ repo, settings, sections }) => (
  <AbsoluteFill style={{ backgroundColor: colors.bg, color: colors.text, fontFamily: fonts.sans }}>
    <Series>
      {sections.map((section, i) => (
        <Series.Sequence key={section.id} name={section.title} durationInFrames={toFrames(section.durationSeconds)}>
          <SectionFrame section={section} index={i} sections={sections} repo={repo} captions={settings.captions !== false} />
        </Series.Sequence>
      ))}
    </Series>
  </AbsoluteFill>
);
