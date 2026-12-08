import React from "react";
import { spring } from "remotion";
import type { Theme } from "./types";

export const FPS = 30;
export const WIDTH = 1920;
export const HEIGHT = 1080;
/** Every section opens with a 1.5 s title card. */
export const TITLE_FRAMES = 45;
export const MARGIN_X = 110;
/** Content starts below the chapter header. */
export const CONTENT_TOP = 150;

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

/** The template's own bright theme, used when the repo has no UI colours of its own.
 *  Keep in sync with DEFAULT in scripts/ui_theme.py (a test checks this). */
export const DEFAULT_THEME: Theme = {
  mode: "dark",
  background: ["#1d1654", "#16206a", "#0b3460"],
  glow: ["#b18cff59", "#3ee0ff47"],
  surface: "#231f5c",
  text: "#ffffff",
  muted: "#c9cdf5",
  accent: "#ffc93c",
  onAccent: "#14104a",
  palette: ["#3ee0ff", "#b18cff", "#ff6fb1", "#4ef08a", "#ffc93c", "#ff9a52"],
};

/** `hex` (#rrggbb) with an alpha of `a` (0-1). */
export const alpha = (hex: string, a: number) => hex.slice(0, 7) + Math.round(a * 255).toString(16).padStart(2, "0");

/** `hex` moved `t` of the way to black. */
const darken = (hex: string, t: number) =>
  "#" + [1, 3, 5].map((i) => Math.round(parseInt(hex.slice(i, i + 2), 16) * (1 - t)).toString(16).padStart(2, "0")).join("");

/** Everything the templates draw with, derived from a theme (scripts/ui_theme.py checks its contrast). */
export function makeLook(t: Theme) {
  const dark = t.mode === "dark";
  const [b0, b1, b2] = t.background;
  const deep = darken(b1, 0.45);
  const colors = {
    text: t.text,
    muted: t.muted,
    accent: t.accent,
    onAccent: t.onAccent,
    surface: t.surface,
    border: alpha(t.text, dark ? 0.18 : 0.14),
    panel: dark ? alpha(t.text, 0.08) : alpha(t.surface, 0.9),
    pillDone: alpha(t.text, dark ? 0.12 : 0.1),
    pillNext: alpha(t.text, 0.04),
    /** Behind captions and diagram labels, which sit on top of other drawing. */
    overlay: dark ? alpha(deep, 0.86) : alpha(t.surface, 0.95),
    terminal: dark ? alpha(darken(b1, 0.55), 0.8) : alpha(t.surface, 0.95),
    shadow: dark ? "0 10px 30px rgba(5, 4, 30, 0.35)" : "0 8px 24px rgba(40, 32, 12, 0.10)",
  };
  const pick = (i: number) => t.palette[((i % t.palette.length) + t.palette.length) % t.palette.length];
  const [g0, g1] = t.glow ?? [];
  const background = [
    g0 ? `radial-gradient(1200px 700px at 12% 8%, ${g0}, transparent 60%)` : "",
    g1 ? `radial-gradient(1100px 700px at 92% 95%, ${g1}, transparent 60%)` : "",
    `linear-gradient(135deg, ${b0} 0%, ${b1} 50%, ${b2} 100%)`,
  ].filter(Boolean).join(", ");
  const panel = { background: colors.panel, border: `2px solid ${colors.border}`, borderRadius: 18, boxShadow: colors.shadow } as const;
  /** A panel with a coloured top edge and a faint tint of the same colour. */
  const tinted = (color: string) => ({
    ...panel,
    background: dark
      ? `linear-gradient(180deg, ${color}26, ${color}0d)`
      : `linear-gradient(180deg, ${color}1f, ${color}08), ${colors.panel}`,
    border: `2px solid ${color}66`,
    borderTop: `5px solid ${color}`,
  });
  return { mode: t.mode, colors, pick, background, panel, tinted };
}

export type Look = ReturnType<typeof makeLook>;
export const LookContext = React.createContext<Look>(makeLook(DEFAULT_THEME));
/** The current video's colours: `const { colors, pick, panel, tinted } = useLook();` */
export const useLook = () => React.useContext(LookContext);
