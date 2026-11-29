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
Captions are on by default. A TTS voiceover is optional.

See [`examples/`](examples/) for a sample storyboard and the video rendered from it.

## Requirements

- Python 3.8+ (standard library only; TOML manifests are parsed on 3.11+)
- Node.js 18+ and npm
- About 800 MB of disk space for Remotion and its headless Chrome (downloaded on first render)
- Optional: `OPENAI_API_KEY` for the voiceover

## Install

Clone into your Claude skills folder:

```bash
git clone <this-repo-url> ~/.claude/skills/repo-explainer-video
```

For a single project, clone it into `<project>/.claude/skills/repo-explainer-video` instead.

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

# 4. Render the MP4, plus one PNG per section for a visual check
python scripts/render.py out/storyboard.json --repo path/to/repo --frames
```

`render.py` options: `-o` (output path), `--frames` (save stills to `out/frames/`) and
`--workdir` (Remotion work directory, default `~/.cache/repo-explainer-video`).

### Narration

Set `"narration": true` in the storyboard's `settings` and export `OPENAI_API_KEY`.
`render.py` sends each section's narration text to the OpenAI speech API
(`gpt-4o-mini-tts`, voice `alloy`; set `OPENAI_BASE_URL` to use a compatible endpoint),
and lengthens any section whose audio doesn't fit. If the key is missing or a request
fails, it prints a warning and renders with captions only. Narration text is sent to
OpenAI only when you turn narration on and provide a key.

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
- **`scripts/validate_storyboard.py`** checks the schema, section order, diagram edges,
  total length (within 10% of the target), narration pace, and with `--repo`, that every
  path in the video exists.
- **`templates/remotion/`** is the Remotion project: one React component per section in
  `src/sections/`, plus the title cards, progress bar and captions. The architecture
  diagram lays modules out by dependency depth and adds them one at a time.
- **`scripts/render.py`** copies the template into the work directory, installs npm
  dependencies once, optionally creates the voiceover, renders the MP4, and reports the
  measured duration.

## Limitations

- Rendering is CPU-bound: a 90 s video took about 6.5 minutes on the test machine.
- Import resolution uses regular expressions, not a compiler. Dynamic imports, build-time
  aliases outside `tsconfig.json` (such as Vite or webpack aliases), and languages not
  listed above produce no graph edges. Claude is told to read the code in that case.
- Repos with more than 3,000 source files have their imports sampled, and listing stops
  at 200,000 files. The analysis reports both.
- Fonts come from the system (Inter or Segoe UI if installed), so a video can look slightly
  different on different machines.
- The voiceover has been tested against a mock of the OpenAI speech endpoint, not the live
  service.

## License

MIT. See [LICENSE](LICENSE).
