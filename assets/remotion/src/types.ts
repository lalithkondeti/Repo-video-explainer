// Mirrors references/storyboard.schema.json. `audio`, `audioSeconds` and
// `sentenceTimes` are added by scripts/render.py when a voiceover was made, and
// `code.lines` / `code.language` when a step shows code.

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

/** Lines `from`..`to` (1-based, inclusive) of a file; render.py adds `lines` and `language`. */
export type CodeRef = {
  path: string;
  from: number;
  to: number;
  /** The lines to spotlight, inside from..to. The rest are dimmed. */
  focus?: number[];
  lines?: string[];
  language?: string;
};

export type Step = { label: string; detail?: string; why?: string; path?: string; code?: CodeRef };

export type Entity = { id: string; name: string; path?: string; fields: { name: string; type?: string; key?: boolean }[] };

export type Section =
  | SectionOf<"overview", { summary: string; problem: string; audience: string; facts?: { value: string; label: string }[] }>
  | SectionOf<"tech-stack", { groups: { label: string; items: string[] }[] }>
  | SectionOf<"architecture", { nodes: ArchNode[]; edges: ArchEdge[] }>
  | SectionOf<"data-model", { entities: Entity[]; relations: { from: string; to: string; label?: string }[] }>
  | SectionOf<"key-concepts", { concepts: { term: string; definition: string }[] }>
  | SectionOf<"how-it-works", { flow: string; steps: Step[] }>
  | SectionOf<"design-choices", { choices: { choice: string; why: string; tradeoff?: string; code?: CodeRef }[] }>
  | SectionOf<"watch-outs", { items: { issue: string; impact: string; fix?: string; code?: CodeRef }[] }>
  | SectionOf<"structure", { entries: { path: string; description: string }[] }>
  | SectionOf<"highlights", { items: string[] }>
  | SectionOf<"get-started", { install?: string[]; run?: string[]; test?: string[]; contribute?: string }>
  | SectionOf<"changes", { items: { goal: string; path: string; hint?: string }[] }>
  | SectionOf<"recap", { points: string[]; next?: string; link?: string }>;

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
  settings: { targetSeconds: number; mode?: "quick" | "deep"; captions?: boolean; narration?: boolean; theme?: Theme };
  sections: Section[];
};

/** Size of the content area a section template may draw in, in pixels. */
export type Box = { width: number; height: number };

/** Where each narration sentence is on screen, in frames from the start of the content. */
export type Beat = { from: number; to: number };
