import { spring } from "remotion";

export const FPS = 30;
export const WIDTH = 1920;
export const HEIGHT = 1080;
/** Every section opens with a 1.5 s title card. */
export const TITLE_FRAMES = 45;
export const MARGIN_X = 110;
export const CONTENT_TOP = 130;

export const colors = {
  bg: "#0b1020",
  panel: "#141b2f",
  border: "#2a3554",
  text: "#e8ebf4",
  muted: "#9aa3b8",
  accent: "#f5b544",
  accent2: "#5eead4",
};

export const fonts = {
  sans: "Inter, 'Segoe UI', 'Helvetica Neue', Arial, sans-serif",
  mono: "'JetBrains Mono', 'Cascadia Code', Consolas, Menlo, 'DejaVu Sans Mono', monospace",
};

export const toFrames = (seconds: number) => Math.round(seconds * FPS);

/** Fade-and-rise entrance that starts at `start` (frames). */
export function appear(frame: number, start: number) {
  const p = spring({ frame: Math.max(0, frame - start), fps: FPS, config: { damping: 200 }, durationInFrames: 14 });
  return { opacity: p, transform: `translateY(${(1 - p) * 24}px)` };
}

/** Start frame for item `i` of `n`, so all items are in by `share` of `frames`. */
export function stagger(i: number, n: number, frames: number, share = 0.55, maxStep = 18) {
  return 6 + i * Math.min(maxStep, (frames * share) / Math.max(1, n));
}

export const panel = {
  background: colors.panel,
  border: `2px solid ${colors.border}`,
  borderRadius: 18,
} as const;
