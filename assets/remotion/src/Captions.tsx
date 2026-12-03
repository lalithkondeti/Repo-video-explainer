import React from "react";
import { useCurrentFrame } from "remotion";

/** Split narration into short caption lines (about 10 words each). */
function chunk(text: string): string[] {
  const out: string[] = [];
  for (const sentence of text.trim().split(/(?<=[.!?;:])\s+/)) {
    const words = sentence.split(/\s+/).filter(Boolean);
    const parts = Math.ceil(words.length / 11);
    const size = Math.ceil(words.length / Math.max(1, parts));
    for (let i = 0; i < words.length; i += size) out.push(words.slice(i, i + size).join(" "));
  }
  return out;
}

/** Shows each caption line for a share of `frames` proportional to its word count. */
export const Captions: React.FC<{ text: string; frames: number }> = ({ text, frames }) => {
  const frame = useCurrentFrame();
  const lines = chunk(text);
  const counts = lines.map((l) => l.split(" ").length);
  const total = counts.reduce((a, b) => a + b, 0);
  let acc = 0;
  let current: string | null = null;
  for (let i = 0; i < lines.length; i++) {
    const end = ((acc + counts[i]) / total) * frames;
    if (frame < end) {
      current = lines[i];
      break;
    }
    acc += counts[i];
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
          color: "#ffffff",
          background: "rgba(10, 8, 40, 0.82)",
          border: "2px solid rgba(255, 255, 255, 0.14)",
          padding: "14px 30px",
          borderRadius: 14,
        }}
      >
        {current}
      </div>
    </div>
  );
};
