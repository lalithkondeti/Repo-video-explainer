# Section guide

How to turn `analysis.json` (from `scripts/analyze_repo.py`) into each storyboard
section. Field limits are in `storyboard.schema.json`; `scripts/validate_storyboard.py`
enforces them.

## Quick or deep

`settings.mode` picks one of two videos:

- **quick** (default): 30–180 s, best at 80–90 s. One pass over the repo and one traced
  flow, for someone deciding whether to dig in. Sections run 5–40 s.
- **deep**: 240–600 s, best at 5–8 minutes. A chaptered walkthrough for someone about
  to work in the code: up to three traced flows through real code, the data model, the
  design trade-offs and where to start making changes. Sections run up to 120 s, and
  each one opens with a chapter header ("Chapter 3 of 9").

## Rules for every section

- **Ground everything.** Each claim must come from `analysis.json` or from a file you
  opened. If you can't confirm something, leave it out. Every `path` and every code
  range must exist (the validator checks both with `--repo`).
- **Explain, don't list.** The narration says why things are the way they are, not only
  what they are: why the team picked a library, why a step happens before another, what
  a choice costs. A good test is whether a new teammate would learn something they
  couldn't get from reading the folder names.
- **One sentence per item.** In how-it-works, design-choices and changes, the picture
  moves to the next step, choice or item each time the narration starts a new sentence.
  So write exactly one narration sentence per item, in the same order, or the same number
  for every item (two per design choice works well: why, then the trade-off). A sentence
  ends at `.`, `!`, `?`, `;` or `:` followed by a space.
- **Whole sentences make the captions.** Each caption is one narration sentence, so keep
  every sentence to 24 words and 150 characters at most.
- **Narration is spoken (or captioned) prose; on-screen text is short fragments.**
  Don't repeat the narration word for word on screen.
- **Narration pace:** at most 2.8 words per second of `durationSeconds`
  (10 s = 28 words, 20 s = 56 words). A word is anything between spaces, so `net/http`
  and `404` each count as one.
  With `settings.narration` on, give each section about `words / 2.6 + 1.5` seconds
  (23 words = 10 s): Kokoro speaks about 2.6 words a second, pauses included. `render.py`
  lengthens a section whose voiceover doesn't fit and shortens one that would end in more
  than 3 s of silence, so the real length follows the narration; write enough of it.
- Each section opens with a 1.5 s title card, so content gets `durationSeconds - 1.5` s.
- Titles: use `Overview`, `Tech Stack`, `Architecture`, `Data Model`, `Key Concepts`,
  `How It Works` (in a deep video, name the flow: `How an Order Is Placed`),
  `Design Choices`, `Project Structure`, `Highlights` (or `Roadmap`), `Get Started`,
  `Where to Start`.

## Durations

Sections must appear in this order, and their durations must sum to within 10% of
`settings.targetSeconds`. In a deep video, how-it-works may appear up to three times in
a row, once per flow.

| id | quick | deep | |
|---|---|---|---|
| `overview` | 10 s | 20–25 s | |
| `tech-stack` | 8 s | 15–20 s | |
| `architecture` | 16 s | 35–45 s | |
| `data-model` | 15 s | 30–40 s | optional; deep videos of apps with a database |
| `key-concepts` | 10 s | 20–30 s | optional |
| `how-it-works` | 28 s | 45–65 s per flow | deep: 2–3 flows |
| `design-choices` | 14 s | 40–55 s | quick: recommended |
| `structure` | 8 s | 20–25 s | |
| `highlights` | 10 s | 20 s | optional |
| `get-started` | 6 s | 15 s | |
| `changes` | 12 s | 25–30 s | optional in quick, expected in deep |

The quick column adds up to 90 s for overview, tech-stack, architecture, how-it-works,
design-choices, structure and get-started. For another target, or with sections added or
removed, scale every duration by `target / sum(chosen sections)` and round to 0.5 s.
Give the most time to how-it-works: it is the part people remember.

A good deep video (about 7 minutes) is overview 24, tech-stack 20, architecture 40,
data-model 36, key-concepts 28, three flows of 50–60 s each, design-choices 55,
structure 26, get-started 16 and changes 30.

## overview

Purpose: what the project is, the problem it solves and who it is for.

- Sources: `repo.description`, `readme.title`, `readme.summary`, `readme.excerpt`.
- `repo.name` (top level): the project's display name. `repo.tagline`: one line, usually the manifest description.
- `content.summary`: one sentence on what it is. `problem`: what pain it removes.
  `audience`: who uses it (end users, or developers who embed it).
- The tagline and summary appear on the same screen, so they must say different things.
  For example, use the tagline for the one-line pitch and the summary for what's inside.
- `facts` (optional, up to 4): numbers a newcomer would want, counted from the analysis
  or the code, such as `9` API routers, `23` pages or `52` tests. Count them, don't estimate.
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

## data-model (optional)

Purpose: the records the app stores and how they relate, drawn as cards with their key
fields. Best in deep videos of apps with a database.

- Sources: ORM models, schema files or migrations (`models.py`, `schema.prisma`,
  `*.sql`). Read them; don't infer tables from route names.
- 2–6 `entities`, each with `id`, `name`, `path` and up to 6 `fields` (`name`, `type`,
  `key: true` for primary and foreign keys). Pick the fields that explain the story, not
  every column.
- `relations`: `from` → `to` with a short `label` such as `has many` or `belongs to`.
- Narration: what each record is for and the one rule the data enforces that a newcomer
  would trip on (a unique key, a status field that drives the workflow).

## key-concepts (optional)

Domain terms a newcomer must know: 2–5 `term` + `definition` pairs, taken from the
README, docs headings or core type names.

## how-it-works

Purpose: trace one core flow end to end through the real code, such as a request, a CLI
command or a build. A quick video traces one flow; a deep video traces two or three, each
as its own how-it-works section.

- Start from an `entryPoints[]` item or the README's main usage example. Follow the
  calls through the code. Read the files, don't guess the sequence.
- `flow`: names the scenario ("Placing an order"). Up to 6 `steps` in a quick video and
  8 in a deep one, each with a `label` (the action), an optional `detail` (function or
  mechanism), a `path` (the file where it happens) and an optional `why` (why it is
  done this way, shown beside the step).
- `code` (optional, per step): `{ "path", "from", "to", "focus": [first, last] }` shows
  those real lines, highlighted, while the narration is on that step. Pick 6–12 lines
  (16 at most) that show the step happening: the call, the check, the query. Use `focus`
  for the 1–4 lines that matter; the rest are dimmed. `render.py --repo` reads the
  lines, so the code on screen is always what is in the repo. Ranges count from line 1,
  as in an editor.
- Give most steps code. Steps without code show as a step list.
- The narration has one sentence per step, in the same order, and says what the step
  does and why: "The API checks stock before it writes the order, so two vendors can't
  sell the same last item."
- In a deep video, pick flows that cover different parts of the system (a user action,
  a background job, the sign-in), so the three together touch most of the architecture.

## design-choices

Purpose: the decisions that shape the code, why the team made them and what they cost.
This is what turns a tour into an explanation.

- 2–5 `choices`, each with `choice` (what they did, in a few words), `why` (the reason,
  from the code, README, docs or commit messages) and an optional `tradeoff` (what it
  costs or what to watch out for).
- Only state reasons you found or can see in the code. "Uses SQLModel, so one class is
  both the table and the API schema" is grounded; "chose Postgres for scale" is a guess
  unless the repo says so.
- One narration sentence per choice, in order.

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

## changes (optional in quick, expected in deep)

Purpose: "to do this, open that". Where a newcomer starts for the changes they are most
likely to make.

- 2–5 `items`, each with a `goal` ("Add an API endpoint"), the `path` to open first and
  an optional `hint` (the pattern to copy, the file that registers it, the test to add).
- Pick goals from the code's own extension points: route registration, a model, a
  page, a plugin hook. Check that the path is where that change really starts.
- One narration sentence per item, in order.
