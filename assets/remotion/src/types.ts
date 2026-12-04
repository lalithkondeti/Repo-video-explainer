// Mirrors references/storyboard.schema.json. `audio`, `audioSeconds` and
// `sentenceTimes` are added by scripts/render.py when a voiceover was made.

type SectionOf<I extends string, C> = {
  id: I;
  title: string;
  durationSeconds: number;
  narration: string;
  content: C;
  audio?: string;
  audioSeconds?: number;
  /** Start and end of each spoken sentence, in seconds from the start of `audio`. */
  sentenceTimes?: number[][];
};

export type ArchNode = { id: string; label: string; detail?: string; path?: string };
export type ArchEdge = { from: string; to: string; label?: string };

export type Section =
  | SectionOf<"overview", { summary: string; problem: string; audience: string }>
  | SectionOf<"tech-stack", { groups: { label: string; items: string[] }[] }>
  | SectionOf<"architecture", { nodes: ArchNode[]; edges: ArchEdge[] }>
  | SectionOf<"key-concepts", { concepts: { term: string; definition: string }[] }>
  | SectionOf<"how-it-works", { flow: string; steps: { label: string; detail?: string; path?: string }[] }>
  | SectionOf<"structure", { entries: { path: string; description: string }[] }>
  | SectionOf<"highlights", { items: string[] }>
  | SectionOf<"get-started", { install?: string[]; run?: string[]; test?: string[]; contribute?: string }>;

/** Video colours, usually taken from the repo's own UI by scripts/ui_theme.py. */
export type Theme = {
  mode: "dark" | "light";
  /** Three gradient stops, top left to bottom right. */
  background: string[];
  /** Up to two soft colour glows (#rrggbbaa) in opposite corners. */
  glow?: string[];
  surface: string;
  text: string;
  muted: string;
  accent: string;
  /** Text drawn on the accent and palette colours. */
  onAccent: string;
  palette: string[];
};

export type Storyboard = {
  version: 1;
  repo: { name: string; tagline: string };
  settings: { targetSeconds: number; captions?: boolean; narration?: boolean; theme?: Theme };
  sections: Section[];
};

/** Size of the content area a section template may draw in, in pixels. */
export type Box = { width: number; height: number };
