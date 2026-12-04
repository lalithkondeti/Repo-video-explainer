import React from "react";
import { interpolate, useCurrentFrame } from "remotion";
import { CodePanel } from "../CodePanel";
import { activeIndex, itemStarts } from "../timing";
import { appear, fonts, useLook } from "../theme";
import type { Beat, Box, Section } from "../types";

type Content = Extract<Section, { id: "how-it-works" }>["content"];
type Props = { content: Content; box: Box; frames: number; beats: Beat[] };

const clamp = { extrapolateLeft: "clamp", extrapolateRight: "clamp" } as const;

/** Steps follow the narration: one sentence (or a few) per step, in order. */
export const HowItWorks: React.FC<Props> = (props) => {
  const hasCode = props.content.steps.some((s) => s.code?.lines?.length);
  return hasCode ? <CodeWalk {...props} /> : <StepList {...props} />;
};

const Flow: React.FC<{ flow: string }> = ({ flow }) => {
  const { colors } = useLook();
  const frame = useCurrentFrame();
  return (
    <div style={{ fontSize: 30, color: colors.muted, ...appear(frame, 0) }}>
      Tracing: <span style={{ color: colors.text, fontWeight: 800 }}>{flow}</span>
    </div>
  );
};

/** A numbered rail on the left; on the right, the active step and the real code that runs it. */
const CodeWalk: React.FC<Props> = ({ content, box, beats }) => {
  const { colors, pick, panel } = useLook();
  const frame = useCurrentFrame();
  const { steps } = content;
  const n = steps.length;
  const starts = itemStarts(n, beats).map((s, i) => (i === 0 ? Math.min(s, 6) : s));
  const active = activeIndex(frame, starts);
  const step = steps[active];
  const anyWhy = steps.some((s) => s.why);
  const railW = 96;
  const left = railW + 36;
  const width = box.width - left;
  const top = 58; // below the flow line
  const headerH = 64;
  const whyH = anyWhy ? 62 : 0;
  const codeTop = top + headerH + whyH + 18;
  const codeH = box.height - codeTop;
  const gap = Math.min(116, (box.height - top) / n);
  const circle = Math.min(66, gap - 22);
  const enter = appear(frame, starts[active]);

  return (
    <div style={{ position: "relative", height: "100%" }}>
      <Flow flow={content.flow} />
      {steps.map((s, i) => {
        const y = top + gap * i + gap / 2;
        const on = i === active;
        const line = i < n - 1 ? interpolate(frame, [starts[i] + 6, starts[i + 1]], [0, 1], clamp) : 0;
        return (
          <React.Fragment key={i}>
            {i < n - 1 ? (
              <div style={{ position: "absolute", left: railW / 2 - 3, top: y + circle / 2, width: 6, height: (gap - circle) * line, borderRadius: 3, background: pick(i) }} />
            ) : null}
            <div
              style={{
                position: "absolute",
                left: railW / 2 - circle / 2,
                top: y - circle / 2,
                width: circle,
                height: circle,
                borderRadius: circle / 2,
                display: "flex",
                alignItems: "center",
                justifyContent: "center",
                fontSize: circle * 0.46,
                fontWeight: 800,
                color: on ? colors.onAccent : i < active ? colors.text : colors.muted,
                background: on ? pick(i) : colors.surface,
                border: `4px solid ${i <= active ? pick(i) : colors.border}`,
                boxShadow: on ? `0 0 30px ${pick(i)}` : "none",
                transform: `scale(${on ? 1.12 : 1})`,
              }}
            >
              {i + 1}
            </div>
          </React.Fragment>
        );
      })}
      <div key={active} style={{ position: "absolute", left, top, width, height: box.height - top, ...enter }}>
        <div style={{ height: headerH, display: "flex", alignItems: "baseline", gap: 24, whiteSpace: "nowrap", overflow: "hidden" }}>
          <span style={{ fontSize: 44, fontWeight: 800 }}>{step.label}</span>
          {step.detail ? <span style={{ fontSize: 30, color: colors.muted, overflow: "hidden", textOverflow: "ellipsis" }}>{step.detail}</span> : null}
        </div>
        {anyWhy ? (
          <div style={{ height: whyH, display: "flex", alignItems: "center" }}>
            {step.why ? (
              <div style={{ display: "flex", alignItems: "center", gap: 16, fontSize: 29, maxWidth: width, whiteSpace: "nowrap", overflow: "hidden" }}>
                <span style={{ background: pick(active), color: colors.onAccent, fontWeight: 800, borderRadius: 8, padding: "2px 14px", fontSize: 26 }}>WHY</span>
                <span style={{ overflow: "hidden", textOverflow: "ellipsis" }}>{step.why}</span>
              </div>
            ) : null}
          </div>
        ) : null}
        <div style={{ position: "absolute", top: codeTop - top }}>
          {step.code?.lines?.length ? (
            <CodePanel code={step.code} width={width} height={codeH} focusAt={starts[active] + 14} color={pick(active)} />
          ) : (
            <div style={{ ...panel, width, height: Math.min(codeH, 260), boxSizing: "border-box", padding: "36px 44px", display: "flex", flexDirection: "column", justifyContent: "center", gap: 18 }}>
              <div style={{ fontSize: 36, lineHeight: 1.35 }}>{step.detail ?? step.label}</div>
              {step.path ? <div style={{ fontFamily: fonts.mono, fontSize: 28, color: pick(active), fontWeight: 700 }}>{step.path}</div> : null}
            </div>
          )}
        </div>
      </div>
    </div>
  );
};

/** Steps without code: a numbered list traced top to bottom as the narration reaches each one. */
const StepList: React.FC<Props> = ({ content, box, beats }) => {
  const { colors, panel, pick } = useLook();
  const frame = useCurrentFrame();
  const n = content.steps.length;
  const starts = itemStarts(n, beats).map((s, i) => (i === 0 ? Math.min(s, 6) : s));
  const active = activeIndex(frame, starts);
  const header = 76;
  const rowH = Math.min(140, (box.height - header) / n);
  const circle = Math.min(66, rowH - 30);

  return (
    <div style={{ height: "100%" }}>
      <div style={{ height: header }}>
        <Flow flow={content.flow} />
      </div>
      {content.steps.map((s, i) => {
        const on = i === active;
        const line = i < n - 1 ? interpolate(frame, [starts[i] + 8, starts[i + 1]], [0, 1], clamp) : 0;
        return (
          <div key={i} style={{ position: "relative", height: rowH, display: "flex", alignItems: "center", gap: 32, ...appear(frame, starts[i]) }}>
            {i < n - 1 ? (
              <div style={{ position: "absolute", left: circle / 2 - 3, top: rowH / 2 + circle / 2, width: 6, height: (rowH - circle) * line, background: pick(i) }} />
            ) : null}
            <div
              style={{
                width: circle,
                height: circle,
                flexShrink: 0,
                borderRadius: circle / 2,
                display: "flex",
                alignItems: "center",
                justifyContent: "center",
                fontSize: circle * 0.46,
                fontWeight: 800,
                color: on ? colors.onAccent : colors.text,
                background: on ? pick(i) : colors.surface,
                border: `4px solid ${pick(i)}`,
                boxShadow: on ? `0 0 28px ${pick(i)}` : "none",
              }}
            >
              {i + 1}
            </div>
            <div style={{ ...panel, flex: 1, padding: "14px 30px", borderColor: on ? pick(i) : colors.border, boxShadow: on ? `0 0 30px ${pick(i)}66` : panel.boxShadow, display: "flex", alignItems: "baseline", gap: 26, flexWrap: "wrap" }}>
              <span style={{ fontSize: 38, fontWeight: 800 }}>{s.label}</span>
              {s.detail ? <span style={{ fontSize: 30, color: colors.muted }}>{s.detail}</span> : null}
              {s.path ? <span style={{ fontFamily: fonts.mono, fontSize: 25, color: pick(i), fontWeight: 700 }}>{s.path}</span> : null}
            </div>
          </div>
        );
      })}
    </div>
  );
};
