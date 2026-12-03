import { spring } from "remotion";

export const FPS = 30;
export const WIDTH = 1920;
export const HEIGHT = 1080;
/** Every section opens with a 1.5 s title card. */
export const TITLE_FRAMES = 45;
export const MARGIN_X = 110;
export const CONTENT_TOP = 130;

export const colors = {
  bg: "#120f3a",
  panel: "rgba(255, 255, 255, 0.08)",
  panelSolid: "#231f5c",
  border: "rgba(255, 255, 255, 0.18)",
  text: "#ffffff",
  muted: "#c9cdf5",
  accent: "#ffc93c",
  accent2: "#3ee0ff",
};

/** Bright accents, cycled so neighbouring cards, groups and nodes differ. */
export const palette = ["#3ee0ff", "#b18cff", "#ff6fb1", "#4ef08a", "#ffc93c", "#ff9a52"];
export const pick = (i: number) => palette[((i % palette.length) + palette.length) % palette.length];

/** Deep indigo-to-blue gradient with two soft colour glows. */
export const background =
  "radial-gradient(1200px 700px at 12% 8%, rgba(177, 140, 255, 0.35), transparent 60%), " +
  "radial-gradient(1100px 700px at 92% 95%, rgba(62, 224, 255, 0.28), transparent 60%), " +
  "linear-gradient(135deg, #1d1654 0%, #16206a 50%, #0b3460 100%)";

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
  boxShadow: "0 10px 30px rgba(5, 4, 30, 0.35)",
} as const;

/** A panel with a coloured top edge and a faint tint of the same colour. */
export const tinted = (color: string) => ({
  ...panel,
  background: `linear-gradient(180deg, ${color}26, ${color}0d)`,
  border: `2px solid ${color}66`,
  borderTop: `5px solid ${color}`,
});
