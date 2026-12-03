import React from "react";
import { useCurrentFrame, useVideoConfig } from "remotion";
import { useLook } from "./theme";

/** Split a sentence into caption lines of at most 11 words. */
function lines(sentence: string): string[] {
  const words = sentence.split(/\s+/).filter(Boolean);
  const size = Math.ceil(words.length / Math.max(1, Math.ceil(words.length / 11)));
  const out: string[] = [];
  for (let i = 0; i < words.length; i += size) out.push(words.slice(i, i + size).join(" "));
  return out;
}

const wordCount = (s: string) => s.split(/\s+/).filter(Boolean).length;

/**
 * Shows the caption line being spoken. With `times` (start and end of each spoken
 * sentence, in seconds, from scripts/voiceover.py) a sentence's lines share its own
 * time; without them, lines share `frames` by word count.
 */
export const Captions: React.FC<{ text: string; frames: number; times?: number[][] }> = ({ text, frames, times }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const { colors } = useLook();
  const sentences = text.trim().split(/(?<=[.!?;:])\s+/); // keep in sync with scripts/voiceover.py
  const timed = times && times.length === sentences.length ? times : null;
  const total = sentences.reduce((n, s) => n + wordCount(s), 0) || 1;
  let acc = 0;
  let current: string | null = null;
  for (let k = 0; k < sentences.length && current === null; k++) {
    const words = wordCount(sentences[k]);
    const [from, to] = timed
      ? [timed[k][0] * fps, (k + 1 < sentences.length ? timed[k + 1][0] : timed[k][1] + 0.3) * fps]
      : [(acc / total) * frames, ((acc + words) / total) * frames];
    acc += words;
    if (frame >= to) continue;
    const parts = lines(sentences[k]);
    let done = 0;
    for (const part of parts) {
      done += wordCount(part);
      if (frame < from + ((to - from) * done) / Math.max(1, words)) {
        current = part;
        break;
      }
    }
  }
  if (!current) return null;
  return (
    <div style={{ position: "absolute", bottom: 56, left: 0, right: 0, display: "flex", justifyContent: "center" }}>
      <div
        style={{
          maxWidth: 1560,
          fontSize: 42,
          lineHeight: 1.35,
          fontWeight: 600,
          textAlign: "center",
          color: colors.text,
          background: colors.overlay,
          border: `2px solid ${colors.border}`,
          padding: "14px 30px",
          borderRadius: 14,
        }}
      >
        {current}
      </div>
    </div>
  );
};
