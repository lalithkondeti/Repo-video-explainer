---
name: repo-explainer-video
description: Turns a codebase into a 60-90 second MP4 explainer video so new engineers can understand a repo in about a minute. It analyzes the repo's structure (languages, manifests, entry points, module dependency graph, folder tree, README, run/test commands), writes a schema-validated storyboard, and renders Overview, Tech Stack, an animated Architecture diagram, How It Works, Project Structure and Get Started sections with Remotion, in the colours of the project's own UI when it has one. Adds captions and a free local voiceover (Kokoro), or OpenAI or ElevenLabs voices with the user's own key. Works on any language. Use when the user asks to "make a video explaining this repo", for a "repo walkthrough video", an "onboarding video for this codebase", a codebase overview or explainer video, or to explain a project's architecture as a video.
license: MIT
compatibility: Needs Python 3.8+ and Node.js 18+. The first render downloads Remotion and a headless Chrome (about 800 MB).
---

# repo-explainer-video

Make a short explainer video of a whole codebase. The pipeline is fixed:
**analyze → storyboard → validate → render → verify.** The storyboard must come from
the analysis JSON and from files you read, never from guesses.

Paths below such as `scripts/analyze_repo.py` are relative to this skill's
directory. `<repo>` is the repository to explain (usually the current directory).
Outputs go to `out/` in the current directory.

## 1. Settle the inputs

Unless the request already settles all three, ask one short question that covers them
and offers the defaults. A bare "make a video explaining this repo" settles none of them,
so ask:

- **Sections:** default is the six core sections, in this order: Overview, Tech Stack,
  Architecture, How It Works, Project Structure, Get Started. Optional extras:
  Key Concepts and Highlights/Roadmap.
- **Target length:** default 80 s (60–90 s recommended; 30–180 s allowed).
- **Voiceover:** default on, spoken by Kokoro: free, local and no API key, but the first
  use downloads about 350 MB and needs Python 3.10–3.13. Mention that download when you
  ask. Other choices: no voice (captions only), or OpenAI or ElevenLabs if the user has
  their own `OPENAI_API_KEY` or `ELEVENLABS_API_KEY` set; never use a paid voice unless
  the user picks it.

If the user says to just go ahead, or there's no one to ask, use the defaults. Captions
are always on unless the user asks for none (`"captions": false`).

Requirements: Python 3.8+ and Node.js 18+ (`node --version`). If Node is missing,
stop and tell the user.

## 2. Analyze the repo

```bash
python scripts/analyze_repo.py <repo> -o out/analysis.json
```

Read all of `out/analysis.json`. Key fields:

- `languages`, `manifests`, `frameworks`, `infrastructure`: the tech stack.
- `entryPoints`: where execution starts.
- `modules` + `dependencyGraph.edges`: the architecture. `from` imports `to`.
- `tree`, `tests`: the project structure.
- `readme`, `commands`, `contributing`: the overview and get-started content.
- `theme`: the colours of the project's own UI (CSS variables, Tailwind, theme files,
  logo), already adjusted to be readable, or `null` when the repo has no UI.
- `warnings`: gaps you must handle, such as no README, no manifest, a large repo that
  was sampled, or unresolved imports.

If `stats.codeFiles` is 0, tell the user there is no code to explain and stop.

## 3. Read the code the analysis points to

The analysis is a map, not the full story. Before writing, open:

- any architecture doc the team already wrote (a diagram or design section in the README
  or under `docs/`). It gives you the story and the names the team uses; follow it and
  check it against the code rather than inventing your own version,
- the README (`readme.path`), if there is one,
- the top 2–3 `entryPoints` and the main file of each module you plan to show (a library
  often has no entry points; start from the README's usage example or its public API instead),
- the files along the one flow you will trace in How It Works.

Confirm module roles and the call sequence from the code itself. Use the names the team
uses, and show only what runs for real: leave mocks, local-only services and dev
scaffolding off the diagram.

## 4. Write `out/storyboard.json`

Follow `references/storyboard.schema.json` (exact shape and text limits) and
`references/section-guide.md` (what goes in each section, where it comes from, and
how to set durations). The skeleton:

```json
{
  "version": 1,
  "repo": { "name": "...", "tagline": "..." },
  "settings": { "targetSeconds": 80, "captions": true, "narration": true },
  "sections": [
    { "id": "overview", "title": "Overview", "durationSeconds": 10,
      "narration": "...", "content": { "summary": "...", "problem": "...", "audience": "..." } }
  ]
}
```

If `theme` in the analysis is not null, copy `theme.video` unchanged into
`settings.theme`, so the video wears the project's own colours. Otherwise leave
`settings.theme` out and the template's bright default is used.

Section ids, in order: `overview`, `tech-stack`, `architecture`, `key-concepts`,
`how-it-works`, `structure`, `highlights`, `get-started`. Include only the sections the
user chose. Durations must add up to within 10% of `targetSeconds`. Narration is at
most 2.8 words per second of its section.

## 5. Validate (repeat until OK)

```bash
python scripts/validate_storyboard.py out/storyboard.json --repo <repo>
```

Fix every reported problem in the storyboard and run it again. `--repo` checks that
every path shown in the video exists.

## 6. Render

```bash
python scripts/render.py out/storyboard.json --repo <repo> --frames
```

For a paid voice the user chose, add `--tts openai` or `--tts elevenlabs`; `--voice NAME`
picks a voice (Kokoro default `af_heart`; see the README for others).

This writes `out/<name>-explainer.mp4` and one still per section in `out/frames/`.
The first run installs Remotion and downloads a headless Chrome (about 800 MB in total),
plus the Kokoro voice (about 350 MB) when narration is on, all cached in
`~/.cache/repo-explainer-video` (`--workdir DIR` moves the cache). Rendering a 60–90 s video then takes several minutes
(about 4–7 minutes on a typical laptop), so run it in the background if your
environment times out long commands. A `WARNING:` line about the voiceover means the
video was rendered with captions only. Pass that on to the user.

If the render fails with "Could not download Chrome Headless Shell", the network is
blocking Remotion's browser download. Tell the user, and only if they agree, run again
with `--browser-executable <path to an installed Chrome or Chromium>`.

## 7. Verify before you report

- The `done:` line gives the measured MP4 duration. It should be within 10% of the
  target. (Narration can lengthen sections; the warnings say by how much.)
- Look at `out/frames/contact-sheet.png` (every section in one image), then open the
  PNG of any section that looks off. Each still is taken 90% of the way through its
  section, after every item has appeared. Check that the sections are in order, all text
  is readable and nothing is clipped or overlapping, and the diagram shows every node and
  edge label. The validator can't check layout, so this is the only check for it.
- If something looks wrong, shorten the text, use fewer nodes or steps, or flatten the
  graph. Dropping a long edge that crosses the diagram often helps. Then validate and
  render again.

## 8. Report

Tell the user:
- the MP4 path and its duration,
- the sections included,
- whether the voiceover was used (and which voice) or fell back to captions,
- the colours used: the project's own (name the files in `theme.sources` and the accent)
  or the default theme because no UI was found,
- any analysis warnings that limited accuracy.

Suggest adding `out/` to `.gitignore`.
