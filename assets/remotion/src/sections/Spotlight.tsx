import React from "react";
import { useCurrentFrame } from "remotion";
import { CodePanel } from "../CodePanel";
import { activeIndex, itemStarts } from "../timing";
import { appear, useLook } from "../theme";
import type { Beat, Box, CodeRef } from "../types";

/** One item of a spotlight list: a title, one or two labelled lines, and optionally the code that shows it. */
export type SpotItem = { title: string; first: { label: string; text: string }; second?: { label: string; text: string }; code?: CodeRef };

const SANS_EM = 0.52; // average advance width of a sans-serif character, in em

/** Lines `text` wraps to at `fontSize` in `width` px (a word-wrap estimate). */
export function wrapLines(text: string, fontSize: number, width: number) {
  const perLine = Math.max(1, Math.floor(width / (fontSize * SANS_EM)));
  let lines = 1;
  let used = 0;
  for (const word of text.split(/\s+/).filter(Boolean)) {
    const len = word.length;
    if (used === 0) used = len;
    else if (used + 1 + len <= perLine) used += 1 + len;
    else {
      lines += 1;
      used = len;
    }
  }
  return lines;
}

/**
 * One item at a time, big, in step with the narration. Without code, a numbered list on
 * the left keeps the place and a card on the right gives the reasons. When the item shows
 * code, the card spans the top with its two lines side by side, and the real lines fill
 * the rest, so the reason and the code that proves it are on screen together.
 */
export const Spotlight: React.FC<{ items: SpotItem[]; box: Box; beats: Beat[] }> = ({ items, box, beats }) => {
  const frame = useCurrentFrame();
  const n = items.length;
  const starts = itemStarts(n, beats).map((s, i) => (i === 0 ? Math.min(s, 6) : s));
  const active = activeIndex(frame, starts);
  // Give every item code or none: the layout is chosen for the whole list.
  const withCode = items.some((x) => x.code?.lines?.length);
  return withCode ? (
    <CodeCard items={items} active={active} box={box} start={starts[active]} />
  ) : (
    <ListCard items={items} active={active} box={box} starts={starts} />
  );
};

const Label: React.FC<{ text: string; color: string }> = ({ text, color }) => (
  <div style={{ fontSize: 24, letterSpacing: 3, fontWeight: 800, color, marginBottom: 8 }}>{text}</div>
);

const ListCard: React.FC<{ items: SpotItem[]; active: number; box: Box; starts: number[] }> = ({ items, active, box, starts }) => {
  const { colors, pick, panel, tinted } = useLook();
  const frame = useCurrentFrame();
  const c = items[active];
  return (
    <div style={{ display: "flex", gap: 44, height: box.height, alignItems: "center" }}>
      <div style={{ width: 560, display: "flex", flexDirection: "column", gap: 16 }}>
        {items.map((x, i) => {
          const on = i === active;
          return (
            <div
              key={i}
              style={{
                ...panel,
                padding: "16px 22px",
                display: "flex",
                gap: 18,
                alignItems: "center",
                fontSize: 30,
                fontWeight: on ? 800 : 600,
                color: on ? colors.text : colors.muted,
                borderColor: on ? pick(i) : colors.border,
                boxShadow: on ? `0 0 26px ${pick(i)}55` : panel.boxShadow,
                ...appear(frame, Math.min(starts[i], 6 + i * 6)),
              }}
            >
              <Dot i={i} active={active} size={44} />
              <span style={{ lineHeight: 1.2 }}>{x.title}</span>
            </div>
          );
        })}
      </div>
      <div key={active} style={{ ...tinted(pick(active)), flex: 1, padding: "40px 48px", display: "flex", flexDirection: "column", gap: 30, ...appear(frame, starts[active]) }}>
        <div style={{ fontSize: 48, fontWeight: 800, lineHeight: 1.15 }}>{c.title}</div>
        <div>
          <Label text={c.first.label} color={pick(active)} />
          <div style={{ fontSize: 36, lineHeight: 1.35 }}>{c.first.text}</div>
        </div>
        {c.second ? (
          <div>
            <Label text={c.second.label} color={colors.muted} />
            <div style={{ fontSize: 32, lineHeight: 1.35, color: colors.muted }}>{c.second.text}</div>
          </div>
        ) : null}
      </div>
    </div>
  );
};

/** A numbered circle, filled once its item has been reached. */
const Dot: React.FC<{ i: number; active: number; size: number }> = ({ i, active, size }) => {
  const { colors, pick } = useLook();
  return (
    <span
      style={{
        width: size,
        height: size,
        borderRadius: size / 2,
        flexShrink: 0,
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
        fontSize: size * 0.55,
        fontWeight: 800,
        boxSizing: "border-box",
        background: i <= active ? pick(i) : "transparent",
        color: i <= active ? colors.onAccent : colors.muted,
        border: `3px solid ${i <= active ? pick(i) : colors.border}`,
      }}
    >
      {i + 1}
    </span>
  );
};

const PAD_Y = 26;
const PAD_X = 40;
const TITLE_FS = 42;
const FIRST_FS = 31;
const SECOND_FS = 28;
const LABEL_H = 32;
const GAP = 16;

/** Height of the card for `c` at `width`, with its two lines side by side. */
export function cardHeight(c: SpotItem, width: number) {
  const inner = width - 2 * PAD_X;
  const col = c.second ? (inner - 40) / 2 : inner;
  const title = wrapLines(c.title, TITLE_FS, inner - 260) * TITLE_FS * 1.15;
  const first = wrapLines(c.first.text, FIRST_FS, col) * FIRST_FS * 1.3;
  const second = c.second ? wrapLines(c.second.text, SECOND_FS, col) * SECOND_FS * 1.3 : 0;
  return Math.ceil(2 * PAD_Y + title + GAP + LABEL_H + Math.max(first, second) + 6);
}

const CodeCard: React.FC<{ items: SpotItem[]; active: number; box: Box; start: number }> = ({ items, active, box, start }) => {
  const { colors, pick, tinted } = useLook();
  const frame = useCurrentFrame();
  const c = items[active];
  const cardH = cardHeight(c, box.width);
  const codeH = box.height - cardH - 20;
  const showCode = Boolean(c.code?.lines?.length) && codeH >= 180;
  return (
    <div key={active} style={{ display: "flex", flexDirection: "column", justifyContent: showCode ? "flex-start" : "center", gap: 20, height: box.height, ...appear(frame, start) }}>
      <div style={{ ...tinted(pick(active)), height: cardH, boxSizing: "border-box", padding: `${PAD_Y}px ${PAD_X}px`, display: "flex", flexDirection: "column", justifyContent: "center", gap: GAP }}>
        <div style={{ display: "flex", alignItems: "flex-start", gap: 24 }}>
          <div style={{ flex: 1, fontSize: TITLE_FS, fontWeight: 800, lineHeight: 1.15 }}>{c.title}</div>
          <div style={{ display: "flex", gap: 10, paddingTop: 4 }}>
            {items.map((_, i) => (
              <Dot key={i} i={i} active={active} size={40} />
            ))}
          </div>
        </div>
        <div style={{ display: "flex", gap: 40 }}>
          <div style={{ flex: 1 }}>
            <Label text={c.first.label} color={pick(active)} />
            <div style={{ fontSize: FIRST_FS, lineHeight: 1.3 }}>{c.first.text}</div>
          </div>
          {c.second ? (
            <div style={{ flex: 1 }}>
              <Label text={c.second.label} color={colors.muted} />
              <div style={{ fontSize: SECOND_FS, lineHeight: 1.3, color: colors.muted }}>{c.second.text}</div>
            </div>
          ) : null}
        </div>
      </div>
      {showCode ? <CodePanel code={c.code!} width={box.width} height={codeH} focusAt={start + 20} color={pick(active)} /> : null}
    </div>
  );
};
