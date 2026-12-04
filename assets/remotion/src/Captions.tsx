import React from "react";
import { interpolate, useCurrentFrame } from "remotion";
import { sentences } from "./timing";
import { useLook } from "./theme";
import type { Beat } from "./types";

/** Height kept free at the bottom of the frame for captions. */
export const CAPTION_SPACE = 220;

/**
 * Shows the whole sentence being spoken (up to two lines), switching when the
 * narration moves to the next sentence. `beats` come from sentenceBeats().
 */
export const Captions: React.FC<{ text: string; beats: Beat[] }> = ({ text, beats }) => {
  const frame = useCurrentFrame();
  const { colors } = useLook();
  const parts = sentences(text);
  const k = beats.findIndex((b) => frame >= b.from && frame < b.to);
  if (k < 0 || !parts[k]) return null;
  const opacity = interpolate(frame, [beats[k].from, beats[k].from + 5], [0.35, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  return (
    <div style={{ position: "absolute", bottom: 48, left: 0, right: 0, display: "flex", justifyContent: "center" }}>
      <div
        style={{
          maxWidth: 1640,
          fontSize: 40,
          lineHeight: 1.32,
          fontWeight: 600,
          textAlign: "center",
          textWrap: "balance",
          color: colors.text,
          background: colors.overlay,
          border: `2px solid ${colors.border}`,
          padding: "12px 32px",
          borderRadius: 14,
          opacity,
        }}
      >
        {parts[k]}
      </div>
    </div>
  );
};
