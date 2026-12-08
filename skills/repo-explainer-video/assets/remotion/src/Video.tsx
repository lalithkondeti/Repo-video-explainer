import React from "react";
import { AbsoluteFill, Series } from "remotion";
import { SectionFrame } from "./SectionFrame";
import { DEFAULT_THEME, LookContext, fonts, makeLook, toFrames } from "./theme";
import type { Storyboard } from "./types";

export const Video: React.FC<Storyboard> = ({ repo, settings, sections }) => {
  const look = React.useMemo(() => makeLook(settings.theme ?? DEFAULT_THEME), [settings.theme]);
  return (
    <LookContext.Provider value={look}>
      <AbsoluteFill style={{ background: look.background, color: look.colors.text, fontFamily: fonts.sans }}>
        <Series>
          {sections.map((section, i) => (
            <Series.Sequence key={i} name={section.title} durationInFrames={toFrames(section.durationSeconds)}>
              <SectionFrame section={section} index={i} sections={sections} repo={repo} captions={settings.captions !== false} deep={settings.mode === "deep"} />
            </Series.Sequence>
          ))}
        </Series>
      </AbsoluteFill>
    </LookContext.Provider>
  );
};
