# Section guide

How to turn `analysis.json` (from `scripts/analyze_repo.py`) into each storyboard
section. Field limits are in `storyboard.schema.json`; `scripts/validate_storyboard.py`
enforces them.

## Rules for every section

- **Ground everything.** Each claim must come from `analysis.json` or from a file you
  opened. If you can't confirm something, leave it out. Every `path` must exist
  (the validator checks this with `--repo`).
- **Narration is spoken (or captioned) prose; on-screen text is short fragments.**
  Don't repeat the narration word for word on screen.
- **Narration pace:** at most 2.8 words per second of `durationSeconds`
  (10 s = 28 words, 20 s = 56 words). A word is anything between spaces, so `net/http`
  and `404` each count as one. Captions are generated from the narration.
  With `settings.narration` on, aim for about 2.3 words per second (10 s = 23 words):
  speech is slower than reading (Kokoro speaks about 2.5 words a second, pauses included), and `render.py` lengthens any section whose voiceover
  doesn't fit, which pushes the video past its target.
- Each section opens with a 1.5 s title card, so content gets `durationSeconds - 1.5` s.
- Titles: use `Overview`, `Tech Stack`, `Architecture`, `How It Works`,
  `Project Structure`, `Get Started`, `Key Concepts`, `Highlights` (or `Roadmap`).

## Durations

Sections must appear in this order, and their durations must sum to within 10% of
`settings.targetSeconds`:

| id | default | optional |
|---|---|---|
| `overview` | 10 s | |
| `tech-stack` | 10 s | |
| `architecture` | 20 s | |
| `key-concepts` | 10 s | yes |
| `how-it-works` | 20 s | |
| `structure` | 10 s | |
| `highlights` | 10 s | yes |
| `get-started` | 10 s | |

The defaults add up to 80 s. For another target, or with sections added or removed,
scale every duration by `target / sum(defaults of chosen sections)` and round to 0.5 s.
Keep each section between 5 and 40 s.

## overview

Purpose: what the project is, the problem it solves and who it is for.

- Sources: `repo.description`, `readme.title`, `readme.summary`, `readme.excerpt`.
- `repo.name` (top level): the project's display name. `repo.tagline`: one line, usually the manifest description.
- `content.summary`: one sentence on what it is. `problem`: what pain it removes.
  `audience`: who uses it (end users, or developers who embed it).
- The tagline and summary appear on the same screen, so they must say different things.
  For example, use the tagline for the one-line pitch and the summary for what's inside.
- No README: describe it from manifests, entry points and module names, and say less.

## tech-stack

Purpose: languages, frameworks, key libraries and infrastructure.

- Sources: `languages` (use the top 1–3 by `percent`; ignore tiny shares),
  `frameworks`, `manifests[].dependencies` (runtime before dev), `infrastructure`.
- 2–4 `groups`, such as `Language`, `Framework`, `Libraries`, `Tooling`, `Infrastructure`.
  Use at most 6 items per group, and use the names the project uses. Shorten long module
  paths to their familiar form (e.g. `chi/render` for `github.com/go-chi/render`).
- No manifest: use `languages` and `infrastructure`, plus any imports you saw in the code.

## architecture

Purpose: the main modules and how they connect. This becomes an animated diagram
that adds nodes one at a time, in list order, and draws each edge once both of its
ends are on screen.

- Sources: `modules` (id, path, size) and `dependencyGraph.edges` (`from` imports
  `to`, `imports` = count). Read the main file of each candidate module to name it well.
- 4–7 nodes is the sweet spot (2–8 allowed). Merge small modules. Leave out tests,
  docs and examples unless they matter to the story.
- Edge direction is "uses / calls / depends on": `from` → `to`. A node's level is the
  number of nodes on the longest chain of edges leading to it (nodes with no incoming
  edge are level 1). Keep it to at most 5 levels with at most 4 nodes per level, so it
  lays out left to right; deeper or wider graphs fall back to rows or a grid.
- Edges that would cross a node are drawn as curves around it, but edges can still cross
  each other. Leave out edges that aren't needed for the story, especially long ones
  that skip levels, and keep edge labels to one or two words.
- List nodes in reading order: entry points first, then core, then leaves.
- `label` is a human name ("Router", not `src/router`). `detail` says what it does in a few words.
  `path` is a real directory or file, usually a `modules[].path`. When one module is the
  whole core (for example a Go package at `.`), split it into its main files and give
  each node its file path.
- Few or no edges in the analysis (an unsupported language, or a dynamic framework)?
  Read the entry points and imports yourself, and only draw connections you verified.

## key-concepts (optional)

Domain terms a newcomer must know: 2–5 `term` + `definition` pairs, taken from the
README, docs headings or core type names.

## how-it-works

Purpose: trace one core flow end to end, such as a request, a CLI command or a build.

- Start from an `entryPoints[]` item or the README's main usage example. Follow the
  calls through the code. Read the files, don't guess the sequence.
- `flow`: names the scenario ("Handling an HTTP request"). 2–6 `steps`, each with a
  `label` (the action), an optional `detail` (function or mechanism) and a `path`
  (the file where it happens).
- The narration walks through the same steps in the same order.

## structure

Purpose: a folder map showing where to find things.

- Source: `tree` (directories end with `/`, `files` = file count), plus `tests.dirs`.
  If `tests.dirs` is empty but `tests.files` isn't, the tests sit beside the code (as in
  Go's `*_test.go`), so say that in the description of the source folder.
- 5–8 entries (2–10 allowed): the main source folder(s), tests, config, docs, and
  scripts if useful. Nested entries are indented by depth automatically.
- `description`: what you'd look there for, not a restatement of the name.

## highlights (optional)

2–5 short items covering notable design choices, or a roadmap if the README has one.
Title it `Highlights` or `Roadmap`. Only include items stated in the repo.

## get-started

Purpose: install, run, test, and where to contribute.

- Source: `commands.install/run/test` (`source` says whether the command came from the
  README or was derived from a manifest; prefer README commands), plus `contributing`.
- At most 3 commands per group, each copied exactly from `commands[].cmd` (or from a doc
  you read), never retyped from memory. A library with no run command can omit `run`.
- `contribute`: point to `CONTRIBUTING.md` (if `contributing` is set) or to the
  README's guidance.
