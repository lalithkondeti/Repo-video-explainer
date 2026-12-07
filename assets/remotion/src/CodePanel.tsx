import React from "react";
import Prism from "prismjs";
import "prismjs/components/prism-typescript";
import "prismjs/components/prism-jsx";
import "prismjs/components/prism-tsx";
import "prismjs/components/prism-python";
import "prismjs/components/prism-go";
import "prismjs/components/prism-rust";
import "prismjs/components/prism-java";
import "prismjs/components/prism-kotlin";
import "prismjs/components/prism-scala";
import "prismjs/components/prism-csharp";
import "prismjs/components/prism-c";
import "prismjs/components/prism-cpp";
import "prismjs/components/prism-ruby";
import "prismjs/components/prism-markup-templating";
import "prismjs/components/prism-php";
import "prismjs/components/prism-bash";
import "prismjs/components/prism-sql";
import "prismjs/components/prism-yaml";
import "prismjs/components/prism-json";
import "prismjs/components/prism-swift";
import "prismjs/components/prism-dart";
import "prismjs/components/prism-elixir";
import { interpolate, useCurrentFrame } from "remotion";
import { alpha, fonts, useLook } from "./theme";
import type { CodeRef } from "./types";

type Piece = { text: string; type: string };

/** Flatten Prism's nested tokens into lines of coloured pieces. */
function highlight(code: string, language: string | undefined): Piece[][] {
  const grammar = language ? Prism.languages[language] : undefined;
  const tokens = grammar ? Prism.tokenize(code, grammar) : [code];
  const lines: Piece[][] = [[]];
  const walk = (t: string | Prism.Token | (string | Prism.Token)[], type: string) => {
    if (Array.isArray(t)) return t.forEach((x) => walk(x, type));
    if (typeof t !== "string") return walk(t.content as string | Prism.Token | (string | Prism.Token)[], t.type === "punctuation" && type ? type : t.type);
    t.split("\n").forEach((part, i) => {
      if (i) lines.push([]);
      if (part) lines[lines.length - 1].push({ text: part, type });
    });
  };
  walk(tokens, "");
  return lines;
}

/** Remove the indentation every non-blank line shares; tabs count as four spaces. */
export function dedent(lines: string[]): string[] {
  const expanded = lines.map((l) => l.replace(/\t/g, "    ").replace(/\s+$/, ""));
  const indent = Math.min(...expanded.filter((l) => l.trim()).map((l) => l.length - l.trimStart().length));
  return expanded.map((l) => l.slice(Number.isFinite(indent) ? indent : 0));
}

const MONO_EM = 0.6; // advance width of a monospace character, in em
const TAB_H = 58;
const MIN_FS = 24; // smallest code text that stays readable on a phone
const lineHeight = (fs: number) => Math.floor(fs * 1.5);

/** Font size that fits `rows` lines of up to `cols` characters (plus a gutter) in w x h, within 24-32 px. */
export function codeFontSize(rows: number, cols: number, w: number, h: number) {
  const byHeight = (h - TAB_H - 32) / (Math.max(1, rows) * 1.5);
  const byWidth = (w - 72) / ((cols + 5) * MONO_EM);
  return Math.max(MIN_FS, Math.min(32, Math.floor(Math.min(byHeight, byWidth))));
}

/**
 * Which lines to show when not all `total` fit in `h` even at the smallest size: a
 * window that keeps the focus lines (indexes f0..f1) and as much around them as fits.
 */
export function codeWindow(total: number, h: number, f0: number, f1: number): [number, number] {
  const fit = Math.max(1, Math.floor((h - TAB_H - 32) / lineHeight(MIN_FS)));
  if (total <= fit) return [0, total];
  const spare = Math.max(0, fit - (f1 - f0 + 1));
  let first = Math.max(0, f0 - Math.min(2, Math.floor(spare / 2)));
  first = Math.min(first, total - fit);
  return [first, first + fit];
}

/**
 * Real lines of a file, syntax-highlighted, with the `focus` lines spotlighted and
 * the rest dimmed once `focusAt` (a frame) is reached.
 */
export const CodePanel: React.FC<{ code: CodeRef; width: number; height: number; focusAt: number; color: string }> = ({ code, width, height, focusAt, color }) => {
  const frame = useCurrentFrame();
  const { colors, pick, panel } = useLook();
  const all = code.lines ?? [];
  const [f0, f1] = code.focus && code.focus.length ? [code.focus[0], code.focus[code.focus.length - 1]] : [code.from, code.to];
  // highlight the whole excerpt (so strings and comments that span lines stay right), then show what fits
  const [first, end] = codeWindow(all.length, height, f0 - code.from, f1 - code.from);
  const text = dedent(all);
  const raw = text.slice(first, end);
  const lines = highlight(text.join("\n"), code.language).slice(first, end);
  const fs = codeFontSize(raw.length, Math.max(1, ...raw.map((l) => l.length)), width, height);
  const maxChars = Math.floor((width - 72) / (fs * MONO_EM)) - 5;
  const spot = code.focus && code.focus.length ? interpolate(frame, [focusAt, focusAt + 10], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" }) : 0;
  const lineH = lineHeight(fs);
  // never taller than the lines need, so a short excerpt doesn't sit in an empty panel
  const h = Math.min(height, TAB_H + 32 + raw.length * lineH + 4);
  const tone: Record<string, string> = {
    comment: colors.muted, prolog: colors.muted, doctype: colors.muted, cdata: colors.muted,
    keyword: pick(1), important: pick(1), atrule: pick(1), rule: pick(1), "control-flow": pick(1),
    string: pick(3), char: pick(3), "attr-value": pick(3), "template-string": pick(3), regex: pick(3), url: pick(3),
    function: pick(0), method: pick(0), "function-variable": pick(0), property: pick(0), "attr-name": pick(0),
    "class-name": pick(4), builtin: pick(4), namespace: pick(4), tag: pick(2), selector: pick(2),
    number: pick(5), boolean: pick(5), constant: pick(5), symbol: pick(5),
    decorator: pick(2), annotation: pick(2), punctuation: colors.muted,
  };

  let budget = 0;
  return (
    <div style={{ ...panel, background: colors.terminal, width, height: h, overflow: "hidden", boxSizing: "border-box", display: "flex", flexDirection: "column" }}>
      <div style={{ height: TAB_H, flexShrink: 0, display: "flex", alignItems: "center", gap: 16, padding: "0 24px", borderBottom: `2px solid ${colors.border}` }}>
        {["#ff5f57", "#febc2e", "#28c840"].map((c) => (
          <div key={c} style={{ width: 16, height: 16, borderRadius: 8, background: c, flexShrink: 0 }} />
        ))}
        <span style={{ fontFamily: fonts.mono, fontSize: 26, fontWeight: 700, color, marginLeft: 8, whiteSpace: "nowrap", overflow: "hidden", textOverflow: "ellipsis" }}>{code.path}</span>
        <span style={{ fontFamily: fonts.mono, fontSize: 24, color: colors.muted, whiteSpace: "nowrap" }}>
          lines {code.from + first}–{code.from + end - 1}
        </span>
      </div>
      <div style={{ padding: "16px 0", fontFamily: fonts.mono, fontSize: fs, lineHeight: `${lineH}px` }}>
        {lines.map((pieces, i) => {
          const n = code.from + first + i;
          const inFocus = n >= f0 && n <= f1;
          budget = maxChars;
          return (
            <div key={i} style={{ position: "relative", display: "flex", whiteSpace: "pre", opacity: inFocus ? 1 : 1 - 0.62 * spot }}>
              {inFocus && spot > 0 ? (
                <div style={{ position: "absolute", inset: 0, background: alpha(color, 0.14), borderLeft: `6px solid ${color}`, transformOrigin: "left", transform: `scaleX(${spot})` }} />
              ) : null}
              <span style={{ position: "relative", width: fs * MONO_EM * 4 + 28, textAlign: "right", paddingRight: 20, color: colors.muted, opacity: 0.7, flexShrink: 0 }}>{n}</span>
              <span style={{ position: "relative" }}>
                {pieces.map((p, k) => {
                  if (budget <= 0) return null;
                  const text = p.text.length > budget ? p.text.slice(0, Math.max(0, budget - 1)) + "…" : p.text;
                  budget -= p.text.length;
                  return (
                    <span key={k} style={{ color: tone[p.type] ?? colors.text, fontStyle: p.type === "comment" ? "italic" : undefined, fontWeight: p.type === "keyword" ? 700 : undefined }}>
                      {text}
                    </span>
                  );
                })}
              </span>
            </div>
          );
        })}
      </div>
    </div>
  );
};
