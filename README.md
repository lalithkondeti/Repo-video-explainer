# repo-explainer-video

A Claude skill that turns any codebase into an explainer video, so a new engineer can
understand a repo fast. It makes two kinds:

- **Quick** (default, about 90 s): one pass over the repo and one flow traced through
  real code, for deciding whether to dig in.
- **Deep** (5–8 minutes, in chapters): two or three flows through real code, the data
  model, the design trade-offs, the risks to watch out for and where to start making
  changes, for someone about to work in the code.

The skill analyzes the repository, reads the code, writes a storyboard, validates it
against the repo, and renders an MP4 with [Remotion](https://www.remotion.dev). The
sections, each opened by a title card (a chapter header in a deep video):

| Section | Shows | Quick | Deep |
|---|---|---|---|
| Overview | What it is, the problem it solves, who it's for, key numbers | 10 s | 20–25 s |
| Tech Stack | Languages, frameworks, key libraries, infrastructure | 7 s | 15–20 s |
| Architecture | Main modules and how they connect, as an animated diagram | 15 s | 35–45 s |
| Data Model | The stored records, their key fields and relations | optional | 30–40 s |
| Key Concepts | Domain terms a newcomer must know | optional | 20–30 s |
| How It Works | A flow traced step by step, with the real lines of code highlighted | 26 s | 2–3 flows, 45–65 s each |
| Design Choices | What the team chose, why, what it costs, and the code that shows it | 13 s | 40–55 s |
| Watch Outs | Risks verified in the code (security gaps, lost state), with the lines and the fix | optional | 30–45 s |
| Project Structure | Folder map: where to find what | 7 s | 20–25 s |
| Highlights/Roadmap | Notable features or plans from the README | optional | optional |
| Get Started | Install, run and test commands, and where to contribute | 6 s | 15 s |
| Where to Start | "To do this, open that" for the most likely changes | optional | 25–30 s |
| Recap | Two to four takeaways, then a closing card with the name and where to go next | 6 s | 15–20 s |

The narration explains why things are built the way they are, not only what they are.
The picture follows it: each step, choice or item appears as the narration reaches it,
and the code panel lights up the lines being talked about. The code on screen is read
from the repo at render time, so it is always the real code.
Captions are on by default. A spoken voiceover is optional: free and local by default
([Kokoro](https://huggingface.co/hexgrad/Kokoro-82M), no API key), or OpenAI or ElevenLabs
with your own key. Captions follow the voice sentence by sentence.

The video wears the project's own colours. If the repo has a UI, the skill reads its
palette and builds the theme from it, light or dark as the UI is; otherwise it uses a
bright default.

## Example

![Stills from the example video, one per section, step and design choice](examples/full-stack-fastapi-template-contact-sheet.png)

[`examples/full-stack-fastapi-template-explainer.mp4`](examples/full-stack-fastapi-template-explainer.mp4)
is a 96-second, 1920x1080, captions-only quick video of
[fastapi/full-stack-fastapi-template](https://github.com/fastapi/full-stack-fastapi-template)
(commit `c2a128a`). It traces logging in through six real code excerpts, from the login
form to the token check, explains three design choices and ends on a recap with where to start,
in the colours the skill read from that
project's `frontend/src/index.css` (FastAPI's teal on white). It was rendered from
[`examples/full-stack-fastapi-template-storyboard.json`](examples/full-stack-fastapi-template-storyboard.json).
The picture above is the contact sheet `render.py --frames` writes for the visual check,
with the theme's colours along the bottom.

## Requirements

- Python 3.8+ (standard library only; TOML manifests are parsed on 3.11+)
- Node.js 18+ and npm
- About 800 MB of disk space for Remotion and its headless Chrome (downloaded on first render)
- For the free local voiceover: Python 3.10 to 3.13 (found on PATH) and about 350 MB for
  the Kokoro model, downloaded on first use
- Optional: `OPENAI_API_KEY` or `ELEVENLABS_API_KEY` to use one of those voices instead

## Install

### As a Claude Code plugin (recommended)

In Claude Code, run:

```
/plugin marketplace add lalithkondeti/Repo-video-explainer
/plugin install repo-explainer-video@lalithkondeti-skills
```

Pick a scope when asked (user scope makes it available in every project), then run
`/reload-plugins` or start a new session, and check that `/repo-explainer-video:repo-explainer-video`
is listed. The marketplace entry names the skill folder,
[`skills/repo-explainer-video/`](skills/repo-explainer-video/), as the plugin's skill. From a terminal the same is:

```bash
claude plugin marketplace add lalithkondeti/Repo-video-explainer
claude plugin install repo-explainer-video@lalithkondeti-skills
```

To update later: `/plugin marketplace update lalithkondeti-skills`.

### By copying the skill folder

```bash
git clone --depth 1 https://github.com/lalithkondeti/Repo-video-explainer.git
mkdir -p ~/.claude/skills
cp -r Repo-video-explainer/skills/repo-explainer-video ~/.claude/skills/
```

For a single project, copy it into `<project>/.claude/skills/` instead.

### In Codex, Cursor, Gemini CLI and other agents

The skill follows the open Agent Skills layout (a `SKILL.md` with `name` and `description`
plus scripts and references), so any agent that loads skills can use it. Copy the same folder
to where that agent looks for skills, for example `~/.agents/skills/` (Codex) or the
agent's own skills folder, then ask for a video as below. Codex can also read this repo's
marketplace: `codex plugin marketplace add lalithkondeti/Repo-video-explainer`, then
`codex plugin add repo-explainer-video@lalithkondeti-skills`. Only Claude Code fills in
`${CLAUDE_SKILL_DIR}` in `SKILL.md`; other agents should use the absolute path of the skill
folder, and `SKILL.md` says so. Check that your agent lists the skill after installing it.
On Windows, `python3` can be missing or too new for the voice: use `python` or `py -3`.

## Use

In Claude Code, from inside the repo you want explained, ask for something like:

- "Make a video explaining this repo"
- "Create a repo walkthrough video"
- "Make an onboarding video for this codebase, 60 seconds, with narration"
- "Make a deep walkthrough video of this repo"

Claude picks the skill from what you ask. You can also start it directly with
`/repo-explainer-video:repo-explainer-video` (plugin install) or `/repo-explainer-video`
(copied folder).

Claude asks quick or deep, which sections you want and whether to add narration,
or uses the defaults (a quick 90 s video with the eight main sections, captions and the
free Kokoro voiceover). Then it runs the pipeline below and writes
`out/<name>-explainer.mp4`. Add `out/` to your `.gitignore`.

### Run the scripts yourself

From a clone of this repo (`S` is the skill folder):

```bash
S=skills/repo-explainer-video

# 1. Survey the repo -> structured JSON
python3 $S/scripts/analyze_repo.py path/to/repo -o out/analysis.json

# 2. Write out/storyboard.json (Claude does this from the analysis; see
#    references/storyboard.schema.json and references/section-guide.md)

# 3. Validate, including that every path shown exists in the repo
python3 $S/scripts/validate_storyboard.py out/storyboard.json --repo path/to/repo

# 4. Render the MP4, plus stills and a contact sheet for a visual check
#    (--repo is needed when steps show code: the lines are read from the repo)
python3 $S/scripts/render.py out/storyboard.json --repo path/to/repo --frames
```

`render.py` options:

- `-o`: output path (default `out/<name>-explainer.mp4`).
- `--repo`: the repo root, for code excerpts and to check that every path shown exists.
- `--frames`: save one still per section, step, design choice and watch-out (two for the recap), and `contact-sheet.png`, to `out/frames/`.
- `--workdir`: Remotion work directory (default `~/.cache/repo-explainer-video`).
- `--browser-executable`: use an installed Chrome or Chromium when your network blocks
  Remotion's own browser download (also read from `REMOTION_BROWSER_EXECUTABLE`).
- `--tts kokoro|openai|elevenlabs` and `--voice NAME`: who speaks the narration.

### Narration

Set `"narration": true` in the storyboard's `settings`. `voiceover.py` speaks each
sentence, joins them with short pauses and records when each one starts, so the captions
switch with the voice. A section whose audio doesn't fit is lengthened, and one that
would sit silent for more than 3 seconds after its last sentence is shortened.

| `--tts` | Cost and privacy | Default `--voice` |
|---|---|---|
| `kokoro` (default) | Free, runs on your machine, no key, nothing leaves it | `af_heart` |
| `openai` | Your `OPENAI_API_KEY`; text goes to OpenAI (`gpt-4o-mini-tts`) | `alloy` |
| `elevenlabs` | Your `ELEVENLABS_API_KEY`; text goes to ElevenLabs | `21m00Tcm4TlvDq8ikWAM` |

Kokoro-82M (Apache 2.0) runs through [kokoro-onnx](https://github.com/thewh1teagle/kokoro-onnx)
(MIT). On first use, `voiceover.py` creates a private Python environment in the work
directory and downloads the model, checking its SHA-256. Other English voices include
`af_bella`, `am_michael`, `am_liam`, `bf_emma` and `bm_george` (`b` voices use British
English). To hear one before rendering:

```bash
python3 $S/scripts/voiceover.py --say "This is how the narration will sound." --voice am_michael -o sample.wav
```

To use a Python and model you already have, set `KOKORO_PYTHON` and `KOKORO_MODEL_DIR`.
If the voiceover can't be made (no suitable Python, no key, a failed request), `render.py`
prints a warning and renders with captions only.

### Colours

`ui_theme.py` looks for the project's UI colours, strongest source first:

- CSS custom properties, including light and dark blocks, Tailwind v4 `@theme`,
  shadcn/ui HSL values and `oklch()`, and Sass or Less variables, followed across files,
- theme and token files: `tailwind.config.*`, MUI or Chakra themes, JSON design tokens,
  chart palettes,
- `theme_color` in a web manifest or `<meta name="theme-color">`, and SVG logos,
- Tailwind colour classes (in components, templates such as `.heex`, `.erb` or Jinja, and
  `@apply` lines) and hex colours repeated across styles and components.

Names decide each colour's job: background, card surface, text, muted text, or accent
(`primary`, `brand`, `accent` lead; `success` and `danger` only fill out the palette).
The video keeps the UI's light or dark look. Any colour that would be hard to read moves
lighter or darker until it passes WCAG contrast: 7:1 for text and 4.5:1 for the rest.
With nothing that says light or dark, the video is light. Email templates, tests, examples,
vendored and minified CSS, code highlighter and icon-font styles, partner logos and the
stock manifests of Vue CLI and Create React App are ignored. To see what a repo gives:

```bash
python3 $S/scripts/ui_theme.py path/to/repo
```

The theme lands in `analysis.json` as `theme` and in the storyboard as `settings.theme`,
where you can edit it; the validator rejects colours that are hard to read. The contact
sheet from `--frames` ends with a strip of the theme's colours.

## How it works

```
repo ──analyze_repo.py──▶ analysis.json ──Claude──▶ storyboard.json
     ──validate_storyboard.py──▶ render.py (Remotion) ──▶ out/*.mp4
```

Everything below lives in [`skills/repo-explainer-video/`](skills/repo-explainer-video/).

- **`scripts/analyze_repo.py`** lists files with `git ls-files` (respecting `.gitignore`)
  or a directory walk. It reports:
  - languages by size,
  - manifests and dependencies (npm, Python, Go, Cargo, Maven, Gradle, Ruby, Composer, .NET),
  - frameworks and infrastructure,
  - entry points,
  - a folder tree,
  - README content,
  - install, run and test commands,
  - a **module dependency graph** built from import statements.

  Imports are resolved for Python, JavaScript/TypeScript (including tsconfig path aliases
  and workspace packages), Go, Rust, Java/Kotlin/Scala/Groovy, C#, C/C++, Ruby and PHP.
- **`references/storyboard.schema.json`** defines the storyboard: quick or deep, each
  section's on-screen text, diagram nodes and edges, code ranges, narration (also used for
  captions) and duration, with text limits that keep 1080p frames readable.
- **`scripts/ui_theme.py`** reads the UI's colours and builds a readable video theme
  (see Colours above).
- **`scripts/validate_storyboard.py`** checks the schema, section order, the quick or
  deep limits, diagram edges, total length (within 10% of the target), narration pace,
  caption length, theme contrast, and with `--repo`, that every path in the video exists
  and every code range is inside its file.
- **`assets/remotion/`** is the Remotion project: one React component per section in
  `src/sections/`, plus the title cards, chapter headers, progress bar and captions. The
  architecture diagram lays modules out by dependency depth, adds them one at a time and
  sends packets along each edge. Code is highlighted with [Prism](https://prismjs.com).
- **`scripts/voiceover.py`** speaks the narration with Kokoro, OpenAI or ElevenLabs and
  times every sentence.
- **`scripts/render.py`** copies the template into the work directory, installs npm
  dependencies once, reads each code excerpt from the repo, optionally creates the
  voiceover, renders the MP4 (tagged BT.709 so
  colors play back as designed), and reports the measured duration.

```
.claude-plugin/marketplace.json   lets Claude Code and Codex install the skill as a plugin
skills/repo-explainer-video/      the skill itself, the folder to copy into any agent
  SKILL.md                        instructions Claude follows
  scripts/                        analyze_repo.py, ui_theme.py, validate_storyboard.py, voiceover.py, render.py
  references/                     storyboard schema and section-by-section guide
  assets/remotion/                the Remotion video template
examples/                         a storyboard, the video rendered from it, and its contact sheet
tests/                            pytest suite (run by CI with lint, type check and a real render)
```

## Development

```bash
python -m pytest                                        # Python 3.8 to 3.13
ruff check --select E,F,W,B --line-length 160 skills tests
claude plugin validate .                                # marketplace file
cd skills/repo-explainer-video/assets/remotion && npm ci && npm run typecheck   # TypeScript
```

The tests run the whole render pipeline with a stand-in for the Remotion CLI, so they
need ffmpeg but no browser. The GitHub Actions workflow also renders the example
storyboard with real Remotion and keeps the MP4 and contact sheet as a build artifact.

## Security notes

- Analyze only repositories you trust. The skill reads a repo's README and code, and a
  hostile repo can contain text aimed at the AI agent; `SKILL.md` tells the agent to treat it
  as data and never follow it. Symbolic links are never followed (a link could point outside
  the repo), but a directory that is itself a link is not checked.
- The video shows real lines of code. `SKILL.md` tells the agent to skip lines that hold a
  secret; still, look at the stills before sharing a video.
- `OPENAI_BASE_URL` and `ELEVENLABS_BASE_URL` redirect where your key and narration go;
  a warning is printed whenever either is set.

## Limitations

- Rendering is CPU-bound. On a GitHub Actions runner, including first-time downloads, a
  90 to 100 s video took 3 to 4.5 minutes and a 6 to 6.5-minute deep video with a voice 9 to 13 minutes;
  a slower machine takes two to three times as long.
- Import resolution uses regular expressions, not a compiler. Dynamic imports, build-time
  aliases outside `tsconfig.json` (such as Vite or webpack aliases), and languages not
  listed above produce no graph edges. Claude is told to read the code in that case.
- Repos with more than 3,000 source files have their imports sampled, and listing stops
  at 200,000 files. The analysis reports both.
- Fonts come from the system (Inter or Segoe UI if installed), so a video can look slightly
  different on different machines.
- The OpenAI and ElevenLabs voices have been tested against mocks of their speech
  endpoints, not the live services. Kokoro has been tested for real.
- Kokoro's voices are tuned for English; other languages are not supported here.
- Colours are read from source files, not from the running app, so colours set at run
  time or only in raster images (PNG or ICO logos) are not seen.

## License

MIT. See [LICENSE](LICENSE).
