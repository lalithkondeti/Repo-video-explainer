import React from "react";
import { AbsoluteFill, Html5Audio, Sequence, interpolate, staticFile, useCurrentFrame } from "remotion";
import { CAPTION_SPACE, Captions } from "./Captions";
import { Architecture } from "./sections/Architecture";
import { Changes } from "./sections/Changes";
import { DataModel } from "./sections/DataModel";
import { DesignChoices } from "./sections/DesignChoices";
import { GetStarted } from "./sections/GetStarted";
import { Highlights } from "./sections/Highlights";
import { HowItWorks } from "./sections/HowItWorks";
import { KeyConcepts } from "./sections/KeyConcepts";
import { Overview } from "./sections/Overview";
import { Recap } from "./sections/Recap";
import { Structure } from "./sections/Structure";
import { TechStack } from "./sections/TechStack";
import { WatchOuts } from "./sections/WatchOuts";
import { sentenceBeats } from "./timing";
import { CONTENT_TOP, FPS, HEIGHT, MARGIN_X, TITLE_FRAMES, WIDTH, alpha, fonts, toFrames, useLook } from "./theme";
import type { Beat, Box, Section, Storyboard } from "./types";

const clamp = { extrapolateLeft: "clamp", extrapolateRight: "clamp" } as const;
const pad = (n: number) => String(n).padStart(2, "0");
const CONTENT_START = TITLE_FRAMES - 6;

type Props = {
  section: Section;
  index: number;
  sections: Section[];
  repo: Storyboard["repo"];
  captions: boolean;
  deep: boolean;
};

export const SectionFrame: React.FC<Props> = ({ section, index, sections, repo, captions, deep }) => {
  const frame = useCurrentFrame();
  const total = toFrames(section.durationSeconds);
  const contentFrames = total - CONTENT_START;
  const box: Box = { width: WIDTH - 2 * MARGIN_X, height: HEIGHT - CONTENT_TOP - (captions ? CAPTION_SPACE : 70) };
  // Without a voice, sentences share the section after the title card, as they are read.
  const beats = section.sentenceTimes
    ? sentenceBeats(section.narration, 0, FPS, section.sentenceTimes)
    : sentenceBeats(section.narration, total - CONTENT_START - 4, FPS).map((b) => ({ from: b.from + CONTENT_START, to: b.to + CONTENT_START }));
  const contentBeats = beats.map((b) => ({ from: b.from - CONTENT_START, to: b.to - CONTENT_START }));

  return (
    <AbsoluteFill>
      <Sequence from={CONTENT_START} name="content">
        <Content section={section} index={index} sections={sections} repo={repo} box={box} frames={contentFrames} beats={contentBeats} deep={deep} />
      </Sequence>
      {frame < TITLE_FRAMES + 2 ? (
        <TitleCard title={section.title} index={index} count={sections.length} repoName={repo.name} deep={deep} />
      ) : null}
      {captions ? <Captions text={section.narration} beats={beats} /> : null}
      {section.audio ? <Html5Audio src={staticFile(section.audio)} /> : null}
    </AbsoluteFill>
  );
};

const TitleCard: React.FC<{ title: string; index: number; count: number; repoName: string; deep: boolean }> = ({ title, index, count, repoName, deep }) => {
  const frame = useCurrentFrame();
  const { background, colors, pick } = useLook();
  const enter = interpolate(frame, [0, 10], [0, 1], clamp);
  const exit = interpolate(frame, [TITLE_FRAMES - 8, TITLE_FRAMES + 2], [1, 0], clamp);
  return (
    <AbsoluteFill style={{ background, justifyContent: "center", padding: `0 ${MARGIN_X + 50}px`, opacity: exit }}>
      <div style={{ fontFamily: fonts.mono, color: pick(index), fontSize: 38, letterSpacing: 6, fontWeight: 700, opacity: enter }}>
        {deep ? `CHAPTER ${index + 1} OF ${count}` : `${pad(index + 1)} / ${pad(count)}`}
      </div>
      <div style={{ fontSize: 124, fontWeight: 800, lineHeight: 1.05, marginTop: 16, opacity: enter, transform: `translateX(${(1 - enter) * -40}px)` }}>
        {title}
      </div>
      <div style={{ height: 12, borderRadius: 6, background: `linear-gradient(90deg, ${pick(index)}, ${pick(index + 1)})`, marginTop: 32, width: interpolate(frame, [4, 24], [0, 320], clamp) }} />
      <div style={{ fontSize: 38, color: colors.muted, marginTop: 28, opacity: enter }}>{repoName}</div>
    </AbsoluteFill>
  );
};

/** Chapter number and title, the repo name, and one bar segment per section that fills as it plays. */
const ChapterHeader: React.FC<{ sections: Section[]; index: number; repo: string; frames: number }> = ({ sections, index, repo, frames }) => {
  const { colors, pick } = useLook();
  const frame = useCurrentFrame();
  const done = interpolate(frame, [0, frames], [0, 1], clamp);
  return (
    <div style={{ position: "absolute", top: 38, left: MARGIN_X, right: MARGIN_X }}>
      <div style={{ display: "flex", alignItems: "baseline", gap: 20 }}>
        <span style={{ fontFamily: fonts.mono, fontSize: 30, fontWeight: 700, color: pick(index) }}>{pad(index + 1)}</span>
        <span style={{ fontSize: 36, fontWeight: 800 }}>{sections[index].title}</span>
        <span style={{ flex: 1 }} />
        <span style={{ fontSize: 28, color: colors.muted, fontWeight: 600 }}>{repo}</span>
      </div>
      <div style={{ display: "flex", gap: 8, marginTop: 16 }}>
        {sections.map((s, i) => (
          <div key={i} style={{ flex: s.durationSeconds, height: 8, borderRadius: 4, background: alpha(colors.text.slice(0, 7), 0.12), overflow: "hidden" }}>
            <div style={{ height: "100%", width: `${(i < index ? 1 : i === index ? done : 0) * 100}%`, background: i === index ? colors.accent : alpha(colors.text.slice(0, 7), 0.35) }} />
          </div>
        ))}
      </div>
    </div>
  );
};

type ContentProps = { section: Section; index: number; sections: Section[]; repo: Storyboard["repo"]; box: Box; frames: number; beats: Beat[]; deep: boolean };

const Content: React.FC<ContentProps> = ({ section, index, sections, repo, box, frames, beats, deep }) => {
  const frame = useCurrentFrame();
  const opacity = interpolate(frame, [0, 10], [0, 1], clamp);
  return (
    <AbsoluteFill style={{ opacity }}>
      <ChapterHeader sections={sections} index={index} repo={repo.name} frames={frames} />
      <div style={{ position: "absolute", top: CONTENT_TOP, left: MARGIN_X, width: box.width, height: box.height }}>
        <Body section={section} repo={repo} box={box} frames={frames} beats={beats} deep={deep} />
      </div>
    </AbsoluteFill>
  );
};

const Body: React.FC<{ section: Section; repo: Storyboard["repo"]; box: Box; frames: number; beats: Beat[]; deep: boolean }> = ({ section, repo, box, frames, beats }) => {
  switch (section.id) {
    case "overview":
      return <Overview content={section.content} repo={repo} frames={frames} />;
    case "tech-stack":
      return <TechStack content={section.content} frames={frames} />;
    case "architecture":
      return <Architecture content={section.content} box={box} frames={frames} />;
    case "data-model":
      return <DataModel content={section.content} box={box} frames={frames} />;
    case "key-concepts":
      return <KeyConcepts content={section.content} frames={frames} />;
    case "how-it-works":
      return <HowItWorks content={section.content} box={box} frames={frames} beats={beats} />;
    case "design-choices":
      return <DesignChoices content={section.content} box={box} frames={frames} beats={beats} />;
    case "watch-outs":
      return <WatchOuts content={section.content} box={box} frames={frames} beats={beats} />;
    case "structure":
      return <Structure content={section.content} box={box} frames={frames} />;
    case "highlights":
      return <Highlights content={section.content} frames={frames} />;
    case "get-started":
      return <GetStarted content={section.content} frames={frames} />;
    case "changes":
      return <Changes content={section.content} box={box} frames={frames} beats={beats} />;
    case "recap":
      return <Recap content={section.content} repo={repo} box={box} frames={frames} beats={beats} />;
  }
};
