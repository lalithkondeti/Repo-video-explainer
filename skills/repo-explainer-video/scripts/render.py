#!/usr/bin/env python3
"""Render a repo-explainer-video storyboard to MP4 with Remotion.

Usage:
    python render.py out/storyboard.json [-o out/NAME-explainer.mp4] [--repo PATH] [--frames]
                     [--tts kokoro|openai|elevenlabs] [--voice NAME] [--browser-executable PATH]

Steps: validate the storyboard, copy assets/remotion into a cached work
directory (npm dependencies are installed once), optionally synthesise a
voiceover, render, then report the real duration of the MP4.
Needs Python 3.8+ and Node.js 18+. The first render downloads a headless
Chrome for Remotion; if your network blocks that download, pass
--browser-executable (or set REMOTION_BROWSER_EXECUTABLE) to use a Chrome or
Chromium that is already installed.

Items that show code (how-it-works steps, design choices and watch-outs with
"code") are filled in here with the real lines of the file, read from --repo, so
the video shows the code as it is.

Narration (settings.narration = true) is spoken by scripts/voiceover.py: Kokoro
by default (free, local, no key), or OpenAI / ElevenLabs with your own key. If
the voiceover can't be made, the video is rendered with captions only and a
warning is printed.
"""
import argparse
import copy
import hashlib
import json
import math
import os
import re
import shutil
import struct
import subprocess
import sys
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from validate_storyboard import validate  # noqa: E402
from ui_theme import DEFAULT as DEFAULT_THEME, from_hex  # noqa: E402
from voiceover import DEFAULT_VOICE, make_voiceover  # noqa: E402

TEMPLATE = os.path.join(HERE, "..", "assets", "remotion")
DEFAULT_WORKDIR = os.path.join(os.path.expanduser("~"), ".cache", "repo-explainer-video")
TITLE_SECONDS = 1.5  # keep in sync with TITLE_FRAMES in assets/remotion/src/theme.ts
CONTENT_START = 1.3  # content fades in 6 frames before the title card ends (SectionFrame.tsx)
FPS = 30
TAIL = 1.5  # seconds a voiced section stays on screen after its last sentence
MAX_SILENCE = 3  # a voiced section with more silence than this at its end is shortened
MIN_SECTION = 4
SPLIT = re.compile(r"(?<=[.!?;:])\s+")  # keep in sync with assets/remotion/src/timing.ts
# Sections that show one item at a time, in step with the narration: section id -> list of items.
PACED = {"how-it-works": "steps", "design-choices": "choices", "watch-outs": "items"}
# File extension -> Prism language used to colour code (see assets/remotion/src/CodePanel.tsx).
LANGUAGES = {
    ".py": "python", ".pyi": "python", ".ts": "typescript", ".mts": "typescript", ".cts": "typescript",
    ".tsx": "tsx", ".js": "javascript", ".mjs": "javascript", ".cjs": "javascript", ".jsx": "jsx",
    ".go": "go", ".rs": "rust", ".java": "java", ".kt": "kotlin", ".kts": "kotlin", ".scala": "scala",
    ".cs": "csharp", ".c": "c", ".h": "c", ".cpp": "cpp", ".cc": "cpp", ".hpp": "cpp", ".rb": "ruby",
    ".php": "php", ".sh": "bash", ".bash": "bash", ".sql": "sql", ".yml": "yaml", ".yaml": "yaml",
    ".json": "json", ".swift": "swift", ".dart": "dart", ".ex": "elixir", ".exs": "elixir",
    ".html": "markup", ".vue": "markup", ".svelte": "markup", ".xml": "markup", ".css": "css", ".scss": "css",
}


def log(msg):
    print(f"[render] {msg}", flush=True)


def npx():
    exe = shutil.which("npx")
    if not exe:
        sys.exit("error: Node.js (npx) not found. Install Node.js 18+ from https://nodejs.org")
    return exe


def check_node():
    """Exit with a clear message unless Node.js 18+ is on PATH."""
    node = shutil.which("node")
    if not node:
        sys.exit("error: Node.js not found. Install Node.js 18+ from https://nodejs.org")
    version = subprocess.run([node, "--version"], capture_output=True, text=True).stdout.strip()
    m = re.match(r"v(\d+)", version)
    if m and int(m.group(1)) < 18:
        sys.exit(f"error: Node.js {version} is too old; Remotion needs Node.js 18+")


def run(cmd, cwd, capture=False):
    result = subprocess.run(cmd, cwd=cwd, capture_output=capture, text=True)
    if result.returncode != 0:
        if capture:
            sys.stderr.write(result.stdout + result.stderr)
        sys.exit(f"error: command failed ({result.returncode}): {' '.join(cmd[:4])} ...")
    return result.stdout if capture else None


def prepare_workdir(workdir):
    """Copy the template into workdir and install npm dependencies if they changed."""
    os.makedirs(workdir, exist_ok=True)
    for name in ("package.json", "package-lock.json", "tsconfig.json"):
        src = os.path.join(TEMPLATE, name)
        if os.path.exists(src):
            shutil.copy2(src, os.path.join(workdir, name))
    shutil.rmtree(os.path.join(workdir, "src"), ignore_errors=True)
    shutil.copytree(os.path.join(TEMPLATE, "src"), os.path.join(workdir, "src"))
    shutil.rmtree(os.path.join(workdir, "public"), ignore_errors=True)
    os.makedirs(os.path.join(workdir, "public", "narration"))

    digest = hashlib.sha256()
    for name in ("package.json", "package-lock.json"):
        path = os.path.join(workdir, name)
        if os.path.exists(path):
            with open(path, "rb") as f:
                digest.update(f.read())
    stamp = os.path.join(workdir, ".deps-stamp")
    current = ""
    if os.path.exists(stamp):
        with open(stamp) as f:
            current = f.read()
    if current != digest.hexdigest() or not os.path.isdir(os.path.join(workdir, "node_modules")):
        log("installing Remotion dependencies (first run only)...")
        npm = shutil.which("npm")
        if not npm:
            sys.exit("error: npm not found. Install Node.js 18+ from https://nodejs.org")
        has_lock = os.path.exists(os.path.join(workdir, "package-lock.json"))
        # Dev dependencies (TypeScript, type definitions) are only for checking the template.
        run([npm, "ci" if has_lock else "install", "--omit=dev", "--no-audit", "--no-fund"], workdir)
        with open(stamp, "w") as f:
            f.write(digest.hexdigest())


def media_seconds(path, workdir):
    out = run([npx(), "remotion", "ffprobe", "-v", "error", "-show_entries", "format=duration",
               "-of", "default=noprint_wrappers=1:nokey=1", path], workdir, capture=True)
    return float(out.strip().splitlines()[-1])


def add_narration(sb, workdir, tts, voice):
    """Return a copy of sb with a voiceover per section, or sb unchanged if it can't be made."""
    voiced = copy.deepcopy(sb)
    sections = voiced["sections"]
    rels = [f"narration/{i + 1:02d}-{s['id']}.wav" for i, s in enumerate(sections)]
    log(f"voiceover: {tts}, voice {voice or DEFAULT_VOICE[tts]}, {len(sections)} sections")
    try:
        results = make_voiceover([s["narration"] for s in sections],
                                 [os.path.join(workdir, "public", r) for r in rels], tts, voice, workdir)
    except Exception as e:  # any TTS failure falls back to captions only
        log(f"WARNING: voiceover failed ({e}); rendering with captions only.")
        shutil.rmtree(os.path.join(workdir, "public", "narration"), ignore_errors=True)
        os.makedirs(os.path.join(workdir, "public", "narration"))
        return sb
    for i, s in enumerate(sections):
        seconds = results[i]["seconds"]
        s["audio"], s["audioSeconds"], s["sentenceTimes"] = rels[i], seconds, results[i]["times"]
        if seconds + 0.5 > s["durationSeconds"]:
            longer = math.ceil((seconds + 0.6) * 10) / 10
            log(f"WARNING: {s['id']} voiceover is {seconds:.1f}s; section extended "
                f"from {s['durationSeconds']}s to {longer}s")
            s["durationSeconds"] = longer
        elif s["durationSeconds"] > seconds + MAX_SILENCE:
            # No dead air: the section ends a moment after its last sentence.
            shorter = max(MIN_SECTION, math.ceil((seconds + TAIL) * 10) / 10)
            log(f"{s['id']} voiceover is {seconds:.1f}s; section shortened "
                f"from {s['durationSeconds']}s to {shorter}s")
            s["durationSeconds"] = shorter
    return voiced


def add_code(sb, repo):
    """Return a copy of sb whose code excerpts carry their lines and language, read from repo."""
    filled = copy.deepcopy(sb)
    for s in filled["sections"]:
        for item in s["content"].get(PACED[s["id"]], []) if s["id"] in PACED else []:
            code = item.get("code")
            if not code:
                continue
            if not repo:
                sys.exit(f"error: the {s['id']} section shows code from {code['path']}; pass --repo so it can be read")
            path = os.path.join(repo, code["path"])
            if os.path.islink(path):  # never read through a link: it could point outside the repo
                sys.exit(f"error: {code['path']} is a symbolic link; show the file it points to inside the repo instead")
            with open(path, encoding="utf-8") as f:
                lines = f.read().splitlines()
            code["lines"] = lines[code["from"] - 1:code["to"]]
            ext = os.path.splitext(code["path"])[1].lower()
            if ext in LANGUAGES:
                code["language"] = LANGUAGES[ext]
    return filled


def item_starts(section, n):
    """Seconds into the section at which each of n paced items appears.
    Mirrors sentenceBeats() and itemStarts() in assets/remotion/src/timing.ts."""
    parts = [p for p in SPLIT.split(section["narration"].strip()) if p]
    times = section.get("sentenceTimes")
    if times and len(times) == len(parts):
        beats = [(t[0], times[k + 1][0] if k + 1 < len(times) else t[1] + 0.3) for k, t in enumerate(times)]
    else:
        span = section["durationSeconds"] - CONTENT_START - 4 / FPS
        words = [len(p.split()) for p in parts]
        total = sum(words) or 1
        beats = [(CONTENT_START + span * sum(words[:k]) / total, CONTENT_START + span * sum(words[:k + 1]) / total)
                 for k in range(len(parts))]
    count = len(beats)
    out = []
    for i in range(n):
        if count >= n:
            at = beats[min(count - 1, math.floor(i * count / n + 0.5))][0]
        else:
            x = i * count / n
            k = math.floor(x)
            at = beats[k][0] + (x - k) * (beats[k][1] - beats[k][0])
        out.append(max(CONTENT_START, at))
    out[0] = CONTENT_START
    return out


def still_times(section):
    """When to take stills of a section: one per item for paced sections (late in each item,
    after it has settled), otherwise one 90% into the content (after every item has appeared)."""
    d = section["durationSeconds"]
    if section["id"] == "recap":  # the points once all are up, then the closing card
        close = recap_close(section)
        return [close - 0.5, close + (d - close) * 0.85]
    items = PACED.get(section["id"])
    if not items:
        return [TITLE_SECONDS + (d - TITLE_SECONDS) * 0.9]
    starts = item_starts(section, len(section["content"][items])) + [d]
    return [starts[k] + (starts[k + 1] - starts[k]) * 0.85 for k in range(len(starts) - 1)]


def recap_close(section):
    """Seconds into a recap at which its closing card appears. Mirrors closingStart() in
    assets/remotion/src/sections/Recap.tsx."""
    n = len(section["content"]["points"])
    parts = [p for p in SPLIT.split(section["narration"].strip()) if p]
    if len(parts) > n:  # the closing card comes with the first sentence after the points
        return item_starts(section, len(parts))[n]
    return max(item_starts(section, n)[n - 1] + 1.5, section["durationSeconds"] - 3)


def extract_frames(video, sb, frames_dir, workdir):
    """Save stills of every section (one per step for paced sections) and a contact sheet."""
    shutil.rmtree(frames_dir, ignore_errors=True)
    os.makedirs(frames_dir)
    t = 0.0
    paths = []
    for i, s in enumerate(sb["sections"]):
        times = still_times(s)
        for k, at in enumerate(times):
            suffix = f"-{k + 1}" if len(times) > 1 else ""
            path = os.path.join(frames_dir, f"{i + 1:02d}-{s['id']}{suffix}.png")
            run([npx(), "remotion", "ffmpeg", "-v", "error", "-y", "-ss", f"{t + at:.2f}", "-i", video,
                 "-frames:v", "1", path], workdir, capture=True)
            paths.append(path)
        t += s["durationSeconds"]
    if len(paths) > 1:
        theme = sb["settings"].get("theme") or DEFAULT_THEME
        cols = 3 if len(paths) <= 12 else 4
        paths.append(contact_sheet(paths, os.path.join(frames_dir, "contact-sheet.png"), workdir, theme, cols=cols))
    return paths


def contact_sheet(frames, path, workdir, theme=None, cols=3, w=640, h=360):
    """Tile the section stills into one PNG, so a single look shows the whole video,
    with a strip of the theme's colours underneath (background, surface, text, muted, palette).

    Remotion's bundled ffmpeg has no tiling filters, so ffmpeg only scales each still
    to raw RGB and the grid is assembled and written as a PNG here (standard library)."""
    rows = -(-len(frames) // cols)
    strip = 72 if theme else 0
    # empty cells (fewer sections than the grid holds) take the video's own background colour
    fill = bytes(round(c * 255) for c in from_hex(theme["background"][1])) if theme else b"\0\0\0"
    canvas = bytearray(fill * (cols * w * (rows * h + strip)))
    for i, frame in enumerate(frames):
        result = subprocess.run([npx(), "remotion", "ffmpeg", "-v", "error", "-i", frame, "-vf", f"scale={w}:{h}",
                                 "-f", "image2pipe", "-c:v", "rawvideo", "-pix_fmt", "rgb24", "pipe:1"], cwd=workdir, capture_output=True)
        if result.returncode != 0 or len(result.stdout) != w * h * 3:
            sys.exit(f"error: could not read {frame} for the contact sheet")
        x0, y0 = (i % cols) * w, (i // cols) * h
        for y in range(h):
            start = ((y0 + y) * cols * w + x0) * 3
            canvas[start:start + w * 3] = result.stdout[y * w * 3:(y + 1) * w * 3]
    if theme:  # swatches on a mid-grey band, so both very dark and very light colours show
        swatches = [theme["background"][1], theme["surface"], theme["text"], theme["muted"]] + theme["palette"]
        width, pad = cols * w, 12
        size = (width - pad * (len(swatches) + 1)) // len(swatches)
        grey = b"\x80\x80\x80" * width
        row = bytearray(grey)
        for k, color in enumerate(swatches):
            x = pad + k * (size + pad)
            row[x * 3:(x + size) * 3] = bytes(round(c * 255) for c in from_hex(color)) * size
        for y in range(strip):
            line = row if pad <= y < strip - pad else grey
            start = (rows * h + y) * width * 3
            canvas[start:start + width * 3] = line
    write_png(path, cols * w, rows * h + strip, canvas)
    return path


def write_png(path, width, height, rgb):
    """Write 8-bit RGB pixels as a PNG file."""
    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
    stride = width * 3
    raw = b"".join(b"\0" + bytes(rgb[y * stride:(y + 1) * stride]) for y in range(height))
    with open(path, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n")
        f.write(chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)))
        f.write(chunk(b"IDAT", zlib.compress(raw, 6)))
        f.write(chunk(b"IEND", b""))


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("storyboard")
    ap.add_argument("-o", "--output", help="MP4 path (default: out/<repo-name>-explainer.mp4)")
    ap.add_argument("--repo", help="repo root, to check that every path shown exists")
    ap.add_argument("--frames", action="store_true", help="also save stills (per section, step and design choice) and a contact sheet next to the MP4")
    ap.add_argument("--workdir", default=DEFAULT_WORKDIR, help=f"render work directory (default: {DEFAULT_WORKDIR})")
    ap.add_argument("--tts", choices=sorted(DEFAULT_VOICE), default="kokoro",
                    help="voice provider when settings.narration is on (default: kokoro, free and local)")
    ap.add_argument("--voice", help="voice for --tts (default: %s)" % ", ".join(f"{k} {v}" for k, v in DEFAULT_VOICE.items()))
    ap.add_argument("--browser-executable", default=os.environ.get("REMOTION_BROWSER_EXECUTABLE"),
                    help="use this Chrome/Chromium instead of downloading one "
                         "(default: $REMOTION_BROWSER_EXECUTABLE)")
    args = ap.parse_args()

    with open(args.storyboard, encoding="utf-8") as f:
        sb = json.load(f)
    errors = validate(sb, args.repo)
    if errors:
        print("Storyboard is invalid; fix these and re-run:")
        for e in errors:
            print(f"  - {e}")
        return 1

    slug = re.sub(r"[^a-z0-9]+", "-", sb["repo"]["name"].lower()).strip("-") or "repo"
    output = os.path.abspath(args.output or os.path.join("out", f"{slug}-explainer.mp4"))
    os.makedirs(os.path.dirname(output), exist_ok=True)
    workdir = os.path.abspath(args.workdir)
    browser = None
    if args.browser_executable:
        browser = os.path.abspath(os.path.expanduser(args.browser_executable))
        if not os.path.isfile(browser):
            print(f"error: --browser-executable {args.browser_executable} is not a file")
            return 1

    sb = add_code(sb, args.repo)
    check_node()
    prepare_workdir(workdir)
    if sb["settings"].get("narration"):
        sb = add_narration(sb, workdir, args.tts, args.voice)
    props = os.path.join(workdir, "props.json")
    with open(props, "w", encoding="utf-8") as f:
        json.dump(sb, f, ensure_ascii=False)

    log(f"rendering {len(sb['sections'])} sections -> {output}")
    cmd = [npx(), "remotion", "render", "src/index.ts", "RepoExplainer", output, f"--props={props}",
           "--image-format=png", "--color-space=bt709"]  # bt709 keeps colors bright in players
    if browser:
        cmd.append(f"--browser-executable={browser}")
    run(cmd, workdir)

    seconds = media_seconds(output, workdir)
    log(f"done: {output} ({seconds:.1f}s, target {sb['settings']['targetSeconds']}s)")
    t = 0.0
    for i, s in enumerate(sb["sections"]):
        voice = " +voice" if s.get("audio") else ""
        log(f"  {t:5.1f}s  {i + 1:02d} {s['title']}{voice}")
        t += s["durationSeconds"]
    if args.frames:
        frames_dir = os.path.join(os.path.dirname(output), "frames")
        for p in extract_frames(output, sb, frames_dir, workdir):
            log(f"  frame: {p}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
