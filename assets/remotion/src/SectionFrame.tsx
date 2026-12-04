import React from "react";
import { AbsoluteFill, Html5Audio, Sequence, interpolate, staticFile, useCurrentFrame } from "remotion";
import { Captions } from "./Captions";
import { Architecture } from "./sections/Architecture";
import { GetStarted } from "./sections/GetStarted";
import { Highlights } from "./sections/Highlights";
import { HowItWorks } from "./sections/HowItWorks";
import { KeyConcepts } from "./sections/KeyConcepts";
import { Overview } from "./sections/Overview";
import { Structure } from "./sections/Structure";
import { TechStack } from "./sections/TechStack";
import { CONTENT_TOP, HEIGHT, MARGIN_X, TITLE_FRAMES, WIDTH, fonts, toFrames, useLook } from "./theme";
import type { Box, Section, Storyboard } from "./types";

const clamp = { extrapolateLeft: "clamp", extrapolateRight: "clamp" } as const;
const pad = (n: number) => String(n).padStart(2, "0");

type Props = {
  section: Section;
  index: number;
  sections: Section[];
  repo: Storyboard["repo"];
  captions: boolean;
};

export const SectionFrame: React.FC<Props> = ({ section, index, sections, repo, captions }) => {
  const frame = useCurrentFrame();
  const total = toFrames(section.durationSeconds);
  const contentStart = TITLE_FRAMES - 6;
  const contentFrames = total - contentStart;
  const box: Box = { width: WIDTH - 2 * MARGIN_X, height: HEIGHT - CONTENT_TOP - (captions ? 210 : 90) };
  const captionFrames = section.audioSeconds ? toFrames(section.audioSeconds) : total - 4;

  return (
    <AbsoluteFill>
      <Sequence from={contentStart} name="content">
        <Content section={section} index={index} sections={sections} repo={repo} box={box} frames={contentFrames} />
      </Sequence>
      {frame < TITLE_FRAMES + 2 ? (
        <TitleCard title={section.title} index={index} count={sections.length} repoName={repo.name} />
      ) : null}
      {captions ? <Captions text={section.narration} frames={captionFrames} times={section.sentenceTimes} /> : null}
      {section.audio ? <Html5Audio src={staticFile(section.audio)} /> : null}
    </AbsoluteFill>
  );
};

const TitleCard: React.FC<{ title: string; index: number; count: number; repoName: string }> = ({ title, index, count, repoName }) => {
  const frame = useCurrentFrame();
  const { background, colors, pick } = useLook();
  const enter = interpolate(frame, [0, 10], [0, 1], clamp);
  const exit = interpolate(frame, [TITLE_FRAMES - 8, TITLE_FRAMES + 2], [1, 0], clamp);
  return (
    <AbsoluteFill style={{ background, justifyContent: "center", padding: `0 ${MARGIN_X + 50}px`, opacity: exit }}>
      <div style={{ fontFamily: fonts.mono, color: pick(index), fontSize: 36, letterSpacing: 6, fontWeight: 700, opacity: enter }}>
        {pad(index + 1)} / {pad(count)}
      </div>
      <div style={{ fontSize: 120, fontWeight: 800, marginTop: 12, opacity: enter, transform: `translateX(${(1 - enter) * -40}px)` }}>
        {title}
      </div>
      <div style={{ height: 12, borderRadius: 6, background: `linear-gradient(90deg, ${pick(index)}, ${pick(index + 1)})`, marginTop: 28, width: interpolate(frame, [4, 24], [0, 320], clamp) }} />
      <div style={{ fontSize: 34, color: colors.muted, marginTop: 28, opacity: enter }}>{repoName}</div>
    </AbsoluteFill>
  );
};

const ProgressBar: React.FC<{ sections: Section[]; index: number }> = ({ sections, index }) => {
  const { colors } = useLook();
  return (
  <div style={{ position: "absolute", top: 44, left: MARGIN_X, right: MARGIN_X, display: "flex", gap: 12 }}>
    {sections.map((s, i) => (
      <div
        key={s.id}
        style={{
          fontSize: 22,
          padding: "6px 18px",
          borderRadius: 999,
          whiteSpace: "nowrap",
          overflow: "hidden",
          textOverflow: "ellipsis",
          minWidth: 0,
          color: i === index ? colors.onAccent : i < index ? colors.text : colors.muted,
          background: i === index ? colors.accent : i < index ? colors.pillDone : colors.pillNext,
          border: `2px solid ${i === index ? colors.accent : colors.border}`,
          boxShadow: i === index ? `0 0 24px ${colors.accent}88` : "none",
          fontWeight: i === index ? 700 : 500,
        }}
      >
        {s.title}
      </div>
    ))}
  </div>
  );
};

const Content: React.FC<{ section: Section; index: number; sections: Section[]; repo: Storyboard["repo"]; box: Box; frames: number }> = ({
  section, index, sections, repo, box, frames,
}) => {
  const frame = useCurrentFrame();
  const opacity = interpolate(frame, [0, 10], [0, 1], clamp);
  return (
    <AbsoluteFill style={{ opacity }}>
      <ProgressBar sections={sections} index={index} />
      <div style={{ position: "absolute", top: CONTENT_TOP, left: MARGIN_X, width: box.width, height: box.height }}>
        <Body section={section} repo={repo} box={box} frames={frames} />
      </div>
    </AbsoluteFill>
  );
};

const Body: React.FC<{ section: Section; repo: Storyboard["repo"]; box: Box; frames: number }> = ({ section, repo, box, frames }) => {
  switch (section.id) {
    case "overview":
      return <Overview content={section.content} repo={repo} frames={frames} />;
    case "tech-stack":
      return <TechStack content={section.content} frames={frames} />;
    case "architecture":
      return <Architecture content={section.content} box={box} frames={frames} />;
    case "key-concepts":
      return <KeyConcepts content={section.content} frames={frames} />;
    case "how-it-works":
      return <HowItWorks content={section.content} box={box} frames={frames} />;
    case "structure":
      return <Structure content={section.content} box={box} frames={frames} />;
    case "highlights":
      return <Highlights content={section.content} frames={frames} />;
    case "get-started":
      return <GetStarted content={section.content} frames={frames} />;
  }
};
