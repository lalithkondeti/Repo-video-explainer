import type { Beat } from "./types";

/** Split narration into sentences. Keep in sync with SPLIT in scripts/voiceover.py. */
export const sentences = (text: string) => text.trim().split(/(?<=[.!?;:])\s+/).filter(Boolean);

export const wordCount = (s: string) => s.split(/\s+/).filter(Boolean).length;

/**
 * When each sentence of `text` is said, in frames from the start of the section.
 * With `times` (from scripts/voiceover.py) the voice decides; without them the
 * sentences share `frames` by word count, as captions are read.
 */
export function sentenceBeats(text: string, frames: number, fps: number, times?: number[][]): Beat[] {
  const parts = sentences(text);
  if (times && times.length === parts.length) {
    return parts.map((_, k) => ({
      from: times[k][0] * fps,
      to: (k + 1 < parts.length ? times[k + 1][0] : times[k][1] + 0.3) * fps,
    }));
  }
  const total = parts.reduce((n, s) => n + wordCount(s), 0) || 1;
  let acc = 0;
  return parts.map((s) => {
    const from = (acc / total) * frames;
    acc += wordCount(s);
    return { from, to: (acc / total) * frames };
  });
}

/**
 * Start frame of each of `n` items when the items follow the narration. With at least
 * as many sentences as items, item i starts with sentence round(i * sentences / n), so
 * with one sentence per item the picture changes exactly when the narration moves on.
 * With fewer sentences, items share the sentences' time evenly, so none is skipped.
 * Keep in sync with item_starts() in scripts/render.py.
 */
export function itemStarts(n: number, beats: Beat[], offset = 0): number[] {
  if (!beats.length) return Array.from({ length: n }, () => 0);
  const S = beats.length;
  return Array.from({ length: n }, (_, i) => {
    let at: number;
    if (S >= n) {
      at = beats[Math.min(S - 1, Math.round((i * S) / n))].from;
    } else {
      const x = (i * S) / n;
      const k = Math.floor(x);
      at = beats[k].from + (x - k) * (beats[k].to - beats[k].from);
    }
    return Math.max(0, at - offset);
  });
}

/** Index of the item showing at `frame`, given the items' start frames. */
export const activeIndex = (frame: number, starts: number[]) => {
  let i = 0;
  while (i + 1 < starts.length && frame >= starts[i + 1]) i++;
  return i;
};
