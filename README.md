# repo-explainer-video

A Claude skill that turns any codebase into a 60–90 second explainer video, so a new
engineer can understand a repo in about a minute.

The skill analyzes the repository's structure, writes a storyboard from that analysis,
validates it, and renders an MP4 with [Remotion](https://www.remotion.dev). Every video
has the same sections, each opened by a title card:

| # | Section | Shows | Default length |
|---|---|---|---|
| 1 | Overview | What the project is, the problem it solves, who it's for | 10 s |
| 2 | Tech Stack | Languages, frameworks, key libraries, infrastructure | 10 s |
| 3 | Architecture | Main modules and how they connect, as an animated diagram | 20 s |
| 4 | How It Works | One core flow traced end to end through real files | 20 s |
| 5 | Project Structure | Folder map: where to find what | 10 s |
| 6 | Get Started | Install, run and test commands, and where to contribute | 10 s |

The optional **Key Concepts** and **Highlights/Roadmap** sections can be added.
Captions are on by default. A spoken voiceover is optional: free and local by default
([Kokoro](https://huggingface.co/hexgrad/Kokoro-82M), no API key), or OpenAI or ElevenLabs
with your own key. Captions follow the voice sentence by sentence.

The video wears the project's own colours. If the repo has a UI, the skill reads its
palette and builds the theme from it, light or dark as the UI is; otherwise it uses a
bright default.

## Example

![Every section of the example video, one still each](examples/full-stack-fastapi-template-contact-sheet.png)

[`examples/full-stack-fastapi-template-explainer.mp4`](examples/full-stack-fastapi-template-explainer.mp4)
is a 90-second, 1920x1080, captions-only video of
[fastapi/full-stack-fastapi-template](https://github.com/fastapi/full-stack-fastapi-template)
(commit `f8c6c14`), with all eight sections, in the colours the skill read from that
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

Clone into your Claude skills folder:

```bash
git clone https://github.com/lalithkondeti/Repo-video-explainer.git ~/.claude/skills/repo-explainer-video
```

For a single project, clone it into `<project>/.claude/skills/repo-explainer-video` instead.
Or install it with the [`skills`](https://github.com/vercel-labs/skills) CLI, which finds
the `SKILL.md` at the root of this repo:

```bash
npx skills add lalithkondeti/Repo-video-explainer
```

## Use

In Claude Code, from inside the repo you want explained, ask for something like:

- "Make a video explaining this repo"
- "Create a repo walkthrough video"
- "Make an onboarding video for this codebase, 60 seconds, with narration"

Claude asks which sections you want, the target length and whether to add narration,
or uses the defaults (six core sections, 80 s, captions only). Then it runs the pipeline
below and writes `out/<name>-explainer.mp4`. Add `out/` to your `.gitignore`.

### Run the scripts yourself

```bash
# 1. Survey the repo -> structured JSON
python scripts/analyze_repo.py path/to/repo -o out/analysis.json

# 2. Write out/storyboard.json (Claude does this from the analysis; see
#    references/storyboard.schema.json and references/section-guide.md)

# 3. Validate, including that every path shown exists in the repo
python scripts/validate_storyboard.py out/storyboard.json --repo path/to/repo

# 4. Render the MP4, plus one PNG per section and a contact sheet for a visual check
python scripts/render.py out/storyboard.json --repo path/to/repo --frames
```

`render.py` options:

- `-o`: output path (default `out/<name>-explainer.mp4`).
- `--frames`: save one still per section and `contact-sheet.png` to `out/frames/`.
- `--workdir`: Remotion work directory (default `~/.cache/repo-explainer-video`).
- `--browser-executable`: use an installed Chrome or Chromium when your network blocks
  Remotion's own browser download (also read from `REMOTION_BROWSER_EXECUTABLE`).
- `--tts kokoro|openai|elevenlabs` and `--voice NAME`: who speaks the narration.

### Narration

Set `"narration": true` in the storyboard's `settings`. `scripts/voiceover.py` speaks each
sentence, joins them with short pauses and records when each one starts, so the captions
switch with the voice. Any section whose audio doesn't fit is lengthened.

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
python scripts/voiceover.py --say "This is how the narration will sound." --voice am_michael -o sample.wav
```

To use a Python and model you already have, set `KOKORO_PYTHON` and `KOKORO_MODEL_DIR`.
If the voiceover can't be made (no suitable Python, no key, a failed request), `render.py`
prints a warning and renders with captions only.

### Colours

`scripts/ui_theme.py` looks for the project's UI colours, strongest source first:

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
python scripts/ui_theme.py path/to/repo
```

The theme lands in `analysis.json` as `theme` and in the storyboard as `settings.theme`,
where you can edit it; the validator rejects colours that are hard to read. The contact
sheet from `--frames` ends with a strip of the theme's colours.

## How it works

```
repo ──analyze_repo.py──▶ analysis.json ──Claude──▶ storyboard.json
     ──validate_storyboard.py──▶ render.py (Remotion) ──▶ out/*.mp4
```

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
- **`references/storyboard.schema.json`** defines the storyboard: each section's on-screen
  text, diagram nodes and edges, narration (also used for captions) and duration, with
  text limits that keep 1080p frames readable.
- **`scripts/ui_theme.py`** reads the UI's colours and builds a readable video theme
  (see Colours above).
- **`scripts/validate_storyboard.py`** checks the schema, section order, diagram edges,
  total length (within 10% of the target), narration pace, theme contrast, and with
  `--repo`, that every path in the video exists.
- **`assets/remotion/`** is the Remotion project: one React component per section in
  `src/sections/`, plus the title cards, progress bar and captions. The architecture
  diagram lays modules out by dependency depth and adds them one at a time.
- **`scripts/voiceover.py`** speaks the narration with Kokoro, OpenAI or ElevenLabs and
  times every sentence.
- **`scripts/render.py`** copies the template into the work directory, installs npm
  dependencies once, optionally creates the voiceover, renders the MP4 (tagged BT.709 so
  colors play back as designed), and reports the measured duration.

```
SKILL.md                 instructions Claude follows
scripts/                 analyze_repo.py, ui_theme.py, validate_storyboard.py, voiceover.py, render.py
references/              storyboard schema and section-by-section guide
assets/remotion/         the Remotion video template
examples/                a storyboard, the video rendered from it, and its contact sheet
tests/                   pytest suite (run by CI with lint, type check and a real render)
```

## Development

```bash
python -m pytest                                        # 164 tests, Python 3.8 to 3.13
ruff check --select E,F,W,B --line-length 160 scripts tests
cd assets/remotion && npm ci && npm run typecheck       # TypeScript
```

The tests run the whole render pipeline with a stand-in for the Remotion CLI, so they
need ffmpeg but no browser. The GitHub Actions workflow also renders the example
storyboard with real Remotion and keeps the MP4 and contact sheet as a build artifact.

## Limitations

- Rendering is CPU-bound: a 90 s video took about 2 minutes on a GitHub Actions runner,
  including the first-time download, and about 6.5 minutes on a slower machine.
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
