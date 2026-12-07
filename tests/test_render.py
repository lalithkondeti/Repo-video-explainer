"""Tests for scripts/render.py without a browser.

Remotion needs a headless Chrome, which is too heavy for unit tests. These tests put
fake `node`, `npm` and `npx` commands first on PATH: the fake `npx remotion render`
writes a real (blank) MP4 of the right length with ffmpeg, so everything render.py
does around Remotion runs for real: validation, work directory setup, the dependency
cache, the props file, the voiceover (with a fake Kokoro and a mock speech API), duration checks and frame extraction.
The real render is checked by the GitHub Actions workflow.
"""
import http.server
import json
import os
import shutil
import subprocess
import sys
import threading
import wave
import zlib

import pytest
from conftest import SCRIPTS, minimal_storyboard

import render as render_py
import ui_theme

FFMPEG = shutil.which("ffmpeg")
FFPROBE = shutil.which("ffprobe")
pytestmark = pytest.mark.skipif(not (FFMPEG and FFPROBE), reason="needs ffmpeg and ffprobe")

FAKE_NPX = r'''#!{python}
"""Fake npx: `remotion render|ffmpeg|ffprobe` only. Logs every call."""
import json, os, subprocess, sys
args = sys.argv[1:]
with open(os.environ["FAKE_LOG"], "a") as f:
    f.write(json.dumps(["npx"] + args) + "\n")
assert args[0] == "remotion", args
if args[1] == "render":
    out = args[4]
    props = json.load(open(next(a for a in args if a.startswith("--props=")).split("=", 1)[1]))
    seconds = sum(s["durationSeconds"] for s in props["sections"])
    subprocess.run(["{ffmpeg}", "-v", "error", "-y", "-f", "lavfi", "-i",
                    "color=c=0x0b1020:s=320x180:r=30:d=%s" % seconds, "-pix_fmt", "yuv420p", out], check=True)
elif args[1] == "ffprobe":
    sys.exit(subprocess.run(["{ffprobe}"] + args[2:]).returncode)
elif args[1] == "ffmpeg":
    sys.exit(subprocess.run(["{ffmpeg}"] + args[2:]).returncode)
else:
    sys.exit("unexpected: %r" % args)
'''

FAKE_NPM = r'''#!{python}
import json, os, sys
with open(os.environ["FAKE_LOG"], "a") as f:
    f.write(json.dumps(["npm"] + sys.argv[1:]) + "\n")
os.makedirs("node_modules", exist_ok=True)
'''

FAKE_NODE = r'''#!{python}
import os
print(os.environ.get("FAKE_NODE_VERSION", "v22.0.0"))
'''


@pytest.fixture
def env(tmp_path):
    """Fake toolchain on PATH; returns (environ, log path, work dir)."""
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    for name, text in (("npx", FAKE_NPX), ("npm", FAKE_NPM), ("node", FAKE_NODE)):
        path = bin_dir / name
        path.write_text(text.replace("{python}", sys.executable)
                        .replace("{ffmpeg}", FFMPEG).replace("{ffprobe}", FFPROBE))
        path.chmod(0o755)
    log = tmp_path / "calls.log"
    e = dict(os.environ, PATH=f"{bin_dir}{os.pathsep}{os.environ['PATH']}", FAKE_LOG=str(log))
    for key in ("OPENAI_API_KEY", "ELEVENLABS_API_KEY", "KOKORO_PYTHON", "KOKORO_MODEL_DIR"):
        e.pop(key, None)
    e.pop("REMOTION_BROWSER_EXECUTABLE", None)
    return e, log, tmp_path / "work"


def calls(log):
    if not log.exists():
        return []
    return [json.loads(line) for line in log.read_text().splitlines()]


def render(tmp_path, env_tuple, sb=None, *extra):
    e, _, work = env_tuple
    sb_path = tmp_path / "storyboard.json"
    sb_path.write_text(json.dumps(sb or minimal_storyboard()))
    out = tmp_path / "out" / "demo.mp4"
    cmd = [sys.executable, os.path.join(SCRIPTS, "render.py"), str(sb_path), "-o", str(out),
           "--workdir", str(work), *extra]
    r = subprocess.run(cmd, capture_output=True, text=True, env=e, cwd=tmp_path)
    return r, out


def probe_seconds(path):
    out = subprocess.run([FFPROBE, "-v", "error", "-show_entries", "format=duration",
                          "-of", "default=noprint_wrappers=1:nokey=1", str(path)],
                         capture_output=True, text=True, check=True).stdout
    return float(out)


def swatches(theme):
    return [theme["background"][1], theme["surface"], theme["text"], theme["muted"]] + theme["palette"]


def strip_colours(path, width, height):
    """Colours of the swatches along the middle of the contact sheet's bottom strip."""
    data = open(path, "rb").read()
    raw = zlib.decompress(data[data.index(b"IDAT") + 4:data.index(b"IEND") - 8])
    stride = width * 3 + 1
    row = raw[(height - 36) * stride + 1:(height - 35) * stride]
    found = []
    for x in range(width):
        c = "#" + row[x * 3:x * 3 + 3].hex()
        if c != "#808080" and (not found or found[-1] != c):
            found.append(c)
    return found


def test_contact_sheet_fills_empty_cells_with_the_background(tmp_path, env, monkeypatch):
    """Three stills on a two-column sheet: the fourth cell is the theme's background, not black."""
    monkeypatch.setenv("PATH", env[0]["PATH"])
    monkeypatch.setenv("FAKE_LOG", env[0]["FAKE_LOG"])
    frames = []
    for i, color in enumerate(("red", "green", "blue")):
        frames.append(str(tmp_path / f"{i}.png"))
        subprocess.run([FFMPEG, "-v", "error", "-f", "lavfi", "-i", f"color={color}:s=64x36", "-frames:v", "1", frames[-1]], check=True)
    theme = dict(ui_theme.DEFAULT, background=["#000000", "#faf7f2", "#000000"])
    sheet = render_py.contact_sheet(frames, str(tmp_path / "sheet.png"), str(tmp_path), theme, cols=2, w=64, h=36)
    data = open(sheet, "rb").read()
    raw = zlib.decompress(data[data.index(b"IDAT") + 4:data.index(b"IEND") - 8])
    stride = 2 * 64 * 3 + 1
    row = raw[54 * stride + 1:55 * stride]  # the second row of tiles
    assert row[96 * 3:96 * 3 + 3].hex() == "faf7f2"  # the empty cell
    blue = row[32 * 3:32 * 3 + 3]
    assert blue[0] <= 2 and blue[1] <= 2 and blue[2] >= 253  # the blue still


def test_full_run_with_frames(tmp_path, env):
    r, out = render(tmp_path, env, None, "--frames")
    assert r.returncode == 0, r.stdout + r.stderr
    assert out.exists() and abs(probe_seconds(out) - 30) < 0.2
    assert "done:" in r.stdout and "target 30s" in r.stdout
    frames = sorted(os.listdir(out.parent / "frames"))
    assert frames == ["01-overview.png", "02-architecture.png", "03-get-started.png", "contact-sheet.png"]
    sheet = subprocess.run([FFPROBE, "-v", "error", "-show_entries", "stream=width,height", "-of", "csv=p=0",
                            str(out.parent / "frames" / "contact-sheet.png")], capture_output=True, text=True)
    assert sheet.stdout.strip() == "1920,432"  # three 640x360 tiles in one row, then the colour strip
    assert strip_colours(out.parent / "frames" / "contact-sheet.png", 1920, 432) == swatches(ui_theme.DEFAULT)

    _, log, work = env
    props = json.loads((work / "props.json").read_text())
    assert props == minimal_storyboard()
    assert (work / "src" / "index.ts").exists()  # template copied
    npm_calls = [c for c in calls(log) if c[0] == "npm"]
    assert npm_calls == [["npm", "ci", "--omit=dev", "--no-audit", "--no-fund"]]
    render_call = next(c for c in calls(log) if c[:3] == ["npx", "remotion", "render"])
    assert not any(a.startswith("--browser-executable") for a in render_call)
    assert "--color-space=bt709" in render_call and "--image-format=png" in render_call


def test_dependencies_install_once(tmp_path, env):
    assert render(tmp_path, env)[0].returncode == 0
    assert render(tmp_path, env)[0].returncode == 0
    assert len([c for c in calls(env[1]) if c[0] == "npm"]) == 1


def test_browser_executable_is_passed_to_remotion(tmp_path, env):
    chrome = tmp_path / "chrome"
    chrome.write_text("")
    r, _ = render(tmp_path, env, None, "--browser-executable", str(chrome))
    assert r.returncode == 0, r.stdout + r.stderr
    render_call = next(c for c in calls(env[1]) if c[:3] == ["npx", "remotion", "render"])
    assert f"--browser-executable={chrome}" in render_call


def test_browser_executable_from_environment(tmp_path, env):
    chrome = tmp_path / "chrome"
    chrome.write_text("")
    env[0]["REMOTION_BROWSER_EXECUTABLE"] = str(chrome)
    assert render(tmp_path, env)[0].returncode == 0
    render_call = next(c for c in calls(env[1]) if c[:3] == ["npx", "remotion", "render"])
    assert f"--browser-executable={chrome}" in render_call


def test_missing_browser_executable_is_an_error(tmp_path, env):
    r, _ = render(tmp_path, env, None, "--browser-executable", str(tmp_path / "nope"))
    assert r.returncode == 1 and "is not a file" in r.stdout
    assert calls(env[1]) == []


def test_invalid_storyboard_stops_before_rendering(tmp_path, env):
    sb = minimal_storyboard()
    sb["sections"].reverse()
    r, out = render(tmp_path, env, sb)
    assert r.returncode == 1 and "Storyboard is invalid" in r.stdout
    assert not out.exists() and calls(env[1]) == []


def test_old_node_is_rejected(tmp_path, env):
    env[0]["FAKE_NODE_VERSION"] = "v16.20.0"
    r, _ = render(tmp_path, env)
    assert r.returncode != 0 and "too old" in r.stderr


FAKE_KOKORO = r'''
"""Fake kokoro_onnx: FAKE_TTS_WORD_SECONDS of tone per word, every call logged."""
import json, os

class Kokoro:
    def __init__(self, model, voices):
        assert os.path.exists(model) and os.path.exists(voices)

    def get_voices(self):
        return ["af_heart", "bm_george"]

    def create(self, text, voice, speed, lang):
        with open(os.environ["FAKE_TTS_LOG"], "a") as f:
            f.write(json.dumps([text, voice, lang]) + "\n")
        seconds = float(os.environ.get("FAKE_TTS_WORD_SECONDS", "0.5")) * len(text.split())
        return [0.2] * int(24000 * seconds), 24000
'''


def voiced_storyboard():
    sb = minimal_storyboard()
    sb["settings"]["narration"] = True
    sb["sections"][0]["narration"] = "Demo is a tiny project. Tests use it."
    return sb


@pytest.fixture
def kokoro(tmp_path, env):
    """Point render.py at a fake Kokoro; returns the log of spoken sentences."""
    fake = tmp_path / "fake-kokoro"
    model = tmp_path / "model"
    fake.mkdir()
    model.mkdir()
    (fake / "kokoro_onnx.py").write_text(FAKE_KOKORO)
    for name in ("kokoro-v1.0.onnx", "voices-v1.0.bin"):
        (model / name).write_text("")
    log = tmp_path / "tts.log"
    env[0].update(KOKORO_PYTHON=sys.executable, KOKORO_MODEL_DIR=str(model), PYTHONPATH=str(fake),
                  FAKE_TTS_LOG=str(log))
    return log


def spoken(log):
    return [json.loads(line) for line in log.read_text().splitlines()] if log.exists() else []


def test_kokoro_is_the_default_voice(tmp_path, env, kokoro):
    sb = voiced_storyboard()
    r, out = render(tmp_path, env, sb)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "voiceover: kokoro, voice af_heart, 3 sections" in r.stdout
    assert spoken(kokoro)[:2] == [["Demo is a tiny project.", "af_heart", "en-us"], ["Tests use it.", "af_heart", "en-us"]]

    props = json.loads((env[2] / "props.json").read_text())
    first = props["sections"][0]
    assert first["audio"] == "narration/01-overview.wav"
    with wave.open(str(env[2] / "public" / first["audio"])) as w:
        assert w.getframerate() == 24000 and w.getsampwidth() == 2
        assert abs(w.getnframes() / 24000 - first["audioSeconds"]) < 0.01
    # 5 words, a 0.25 s pause, then 3 words, at 0.5 s a word
    assert first["sentenceTimes"] == [[0, 2.5], [2.75, 4.25]] and first["audioSeconds"] == 4.25
    assert [len(s["sentenceTimes"]) for s in props["sections"]] == [2, 1, 1]
    # no dead air: each section ends 1.5 s after its voice (4 s at least)
    assert [s["durationSeconds"] for s in props["sections"]] == [5.8, 4.5, 4.5]
    assert "overview voiceover is 4.2s; section shortened from 10s to 5.8s" in r.stdout


def test_long_voiceover_extends_its_section(tmp_path, env, kokoro):
    env[0]["FAKE_TTS_WORD_SECONDS"] = "2"
    r, out = render(tmp_path, env, voiced_storyboard())
    assert r.returncode == 0, r.stdout + r.stderr
    props = json.loads((env[2] / "props.json").read_text())
    assert props["sections"][0]["audioSeconds"] == 16.25
    assert props["sections"][0]["durationSeconds"] == 16.9
    assert "overview voiceover is 16.2s; section extended from 10s to 16.9s" in r.stdout
    assert abs(probe_seconds(out) - sum(s["durationSeconds"] for s in props["sections"])) < 0.2


def test_british_voice_uses_british_english(tmp_path, env, kokoro):
    r, _ = render(tmp_path, env, voiced_storyboard(), "--voice", "bm_george")
    assert r.returncode == 0, r.stdout + r.stderr
    assert {(v, lang) for _, v, lang in spoken(kokoro)} == {("bm_george", "en-gb")}


def test_unknown_voice_falls_back_to_captions(tmp_path, env, kokoro):
    r, _ = render(tmp_path, env, voiced_storyboard(), "--voice", "nobody")
    assert r.returncode == 0, r.stdout + r.stderr
    assert "WARNING: voiceover failed (Kokoro failed: unknown Kokoro voice 'nobody'" in r.stdout
    props = json.loads((env[2] / "props.json").read_text())
    assert all("audio" not in s for s in props["sections"])


def test_narration_off_makes_no_voiceover(tmp_path, env, kokoro):
    r, _ = render(tmp_path, env)
    assert r.returncode == 0 and "voiceover" not in r.stdout and spoken(kokoro) == []


class SpeechHandler(http.server.BaseHTTPRequestHandler):
    """Mock of the OpenAI and ElevenLabs speech endpoints: 1 s of 24 kHz PCM per request."""
    requests = []

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        SpeechHandler.requests.append((self.path, self.headers, body))
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"\x10\x00" * 24000)

    def log_message(self, *args):
        pass


@pytest.fixture
def speech_server():
    SpeechHandler.requests = []
    server = http.server.HTTPServer(("127.0.0.1", 0), SpeechHandler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_port}/v1"
    server.shutdown()


def test_openai_voice_with_own_key(tmp_path, env, speech_server):
    env[0].update(OPENAI_API_KEY="test-key", OPENAI_BASE_URL=speech_server, NO_PROXY="127.0.0.1")
    r, _ = render(tmp_path, env, voiced_storyboard(), "--tts", "openai")
    assert r.returncode == 0, r.stdout + r.stderr
    assert len(SpeechHandler.requests) == 4  # one per sentence
    path, headers, body = SpeechHandler.requests[0]
    assert path == "/v1/audio/speech" and headers["Authorization"] == "Bearer test-key"
    assert body == {"model": "gpt-4o-mini-tts", "voice": "alloy", "input": "Demo is a tiny project.", "response_format": "pcm"}
    props = json.loads((env[2] / "props.json").read_text())
    assert props["sections"][0]["sentenceTimes"] == [[0, 1], [1.25, 2.25]]


def test_elevenlabs_voice_with_own_key(tmp_path, env, speech_server):
    env[0].update(ELEVENLABS_API_KEY="el-key", ELEVENLABS_BASE_URL=speech_server, NO_PROXY="127.0.0.1")
    r, _ = render(tmp_path, env, voiced_storyboard(), "--tts", "elevenlabs", "--voice", "abc123")
    assert r.returncode == 0, r.stdout + r.stderr
    path, headers, body = SpeechHandler.requests[0]
    assert path == "/v1/text-to-speech/abc123?output_format=pcm_24000" and headers["xi-api-key"] == "el-key"
    assert body == {"text": "Demo is a tiny project.", "model_id": "eleven_multilingual_v2"}
    props = json.loads((env[2] / "props.json").read_text())
    assert props["sections"][2]["audioSeconds"] == 1


@pytest.mark.parametrize("tts,key", [("openai", "OPENAI_API_KEY"), ("elevenlabs", "ELEVENLABS_API_KEY")])
def test_paid_voice_without_key_falls_back_to_captions(tmp_path, env, tts, key):
    env[0].pop(key, None)
    r, _ = render(tmp_path, env, voiced_storyboard(), "--tts", tts)
    assert r.returncode == 0, r.stdout + r.stderr
    assert f"WARNING: voiceover failed ({key} is not set); rendering with captions only." in r.stdout
    props = json.loads((env[2] / "props.json").read_text())
    assert all("audio" not in s for s in props["sections"])


def test_tts_failure_falls_back_to_captions(tmp_path, env):
    env[0].update(OPENAI_API_KEY="test-key", OPENAI_BASE_URL="http://127.0.0.1:9/v1", NO_PROXY="127.0.0.1")
    r, _ = render(tmp_path, env, voiced_storyboard(), "--tts", "openai")
    assert r.returncode == 0, r.stdout + r.stderr
    assert "WARNING: voiceover failed" in r.stdout
    props = json.loads((env[2] / "props.json").read_text())
    assert all("audio" not in s for s in props["sections"])


# --- code excerpts and paced stills ------------------------------------------------------

def code_section(narration="Read the file. Parse it. Print it.", seconds=12.0):
    return {"id": "how-it-works", "title": "How It Works", "durationSeconds": seconds, "narration": narration,
            "content": {"flow": "Running", "steps": [
                {"label": "Read", "code": {"path": "src/app.py", "from": 2, "to": 3, "focus": [2, 2]}},
                {"label": "Parse"},
                {"label": "Print", "code": {"path": "web/ui.tsx", "from": 1, "to": 1}}]}}


def test_add_code_reads_lines_and_language(make_repo):
    repo = make_repo({"src/app.py": "import os\ndef main():\n\tprint(os.name)\n", "web/ui.tsx": "export const A = () => <b/>;\n"})
    sb = minimal_storyboard()
    sb["sections"].insert(2, code_section())
    filled = render_py.add_code(sb, repo)
    steps = filled["sections"][2]["content"]["steps"]
    assert steps[0]["code"]["lines"] == ["def main():", "\tprint(os.name)"]
    assert steps[0]["code"]["language"] == "python"
    assert steps[2]["code"] == {"path": "web/ui.tsx", "from": 1, "to": 1, "lines": ["export const A = () => <b/>;"], "language": "tsx"}
    assert "code" not in steps[1]
    assert "lines" not in sb["sections"][2]["content"]["steps"][0]["code"]  # the input is left as it was


def test_add_code_needs_the_repo():
    sb = minimal_storyboard()
    sb["sections"].insert(2, code_section())
    with pytest.raises(SystemExit) as e:
        render_py.add_code(sb, None)
    assert "pass --repo" in str(e.value)


def test_unknown_extension_has_no_language(make_repo):
    repo = make_repo({"src/app.py": "a\nb\nc\n", "web/ui.tsx": "x\n"})
    sb = minimal_storyboard()
    section = code_section()
    section["content"]["steps"][0]["code"]["path"] = "src/app.weird"
    sb["sections"].insert(2, section)
    with open(os.path.join(repo, "src", "app.weird"), "w") as f:
        f.write("a\nb\nc\n")
    filled = render_py.add_code(sb, repo)
    assert "language" not in filled["sections"][2]["content"]["steps"][0]["code"]


def test_items_follow_the_sentences_by_word_count():
    # 3 sentences of 2, 2 and 4 words spread over the content time (12 s - 1.3 s title - 4 frames)
    s = code_section("One two. Three four. Five six seven eight.")
    span = 12 - render_py.CONTENT_START - 4 / 30
    starts = render_py.item_starts(s, 3)
    assert starts[0] == render_py.CONTENT_START
    assert starts[1] == pytest.approx(render_py.CONTENT_START + span * 2 / 8)
    assert starts[2] == pytest.approx(render_py.CONTENT_START + span * 4 / 8)


def test_items_follow_the_voice_when_it_is_timed():
    s = code_section()
    s["sentenceTimes"] = [[1.3, 3.0], [4.5, 6.0], [7.25, 9.0]]
    assert render_py.item_starts(s, 3) == [1.3, 4.5, 7.25]


def test_fewer_sentences_than_items_share_them_out():
    # 2 sentences of 2 words each, 3 items: each item gets a third of the time, none is skipped
    s = code_section("Everything happens. Then ends.")
    span = 12 - render_py.CONTENT_START - 4 / 30
    starts = render_py.item_starts(s, 3)
    assert starts == pytest.approx([render_py.CONTENT_START + span * k / 3 for k in range(3)])


def test_one_still_per_step_and_one_per_plain_section():
    s = code_section()
    times = render_py.still_times(s)
    starts = render_py.item_starts(s, 3)
    assert len(times) == 3
    ends = starts[1:] + [12.0]
    for k, t in enumerate(times):
        assert starts[k] < t < ends[k]
    overview = minimal_storyboard()["sections"][0]
    assert render_py.still_times(overview) == [pytest.approx(1.5 + 8.5 * 0.9)]


def test_frames_are_named_per_step(tmp_path, env, make_repo):
    repo = make_repo({"src/app.py": "import os\ndef main():\n    pass\n", "src/db.py": "", "web/ui.tsx": "x\n"})
    sb = minimal_storyboard()
    sb["settings"]["targetSeconds"] = 42
    sb["sections"].insert(2, code_section())
    r, out = render(tmp_path, env, sb, "--frames", "--repo", repo)
    assert r.returncode == 0, r.stdout + r.stderr
    frames = sorted(os.listdir(out.parent / "frames"))
    assert frames == ["01-overview.png", "02-architecture.png", "03-how-it-works-1.png", "03-how-it-works-2.png",
                      "03-how-it-works-3.png", "04-get-started.png", "contact-sheet.png"]
    _, _, work = env
    props = json.loads((work / "props.json").read_text())
    assert props["sections"][2]["content"]["steps"][0]["code"]["lines"] == ["def main():", "    pass"]


def watch_outs_section():
    return {"id": "watch-outs", "title": "Watch Outs", "durationSeconds": 12, "narration": "Writes can race. Errors vanish.",
            "content": {"items": [
                {"issue": "Writes can race", "impact": "Updates get lost.", "code": {"path": "src/app.py", "from": 1, "to": 2}},
                {"issue": "Errors vanish", "impact": "Failures look fine."}]}}


def test_add_code_fills_design_choices_and_watch_outs(make_repo):
    repo = make_repo({"src/app.py": "import os\ndef main():\n    pass\n"})
    sb = minimal_storyboard()
    sb["sections"][2:2] = [
        {"id": "design-choices", "title": "Design Choices", "durationSeconds": 10, "narration": "Plain. Simple.",
         "content": {"choices": [{"choice": "Plain", "why": "Easy", "code": {"path": "src/app.py", "from": 2, "to": 3}},
                                 {"choice": "Simple", "why": "Fast"}]}},
        watch_outs_section(),
    ]
    filled = render_py.add_code(sb, repo)
    assert filled["sections"][2]["content"]["choices"][0]["code"]["lines"] == ["def main():", "    pass"]
    assert filled["sections"][3]["content"]["items"][0]["code"]["lines"] == ["import os", "def main():"]
    assert filled["sections"][3]["content"]["items"][0]["code"]["language"] == "python"
    with pytest.raises(SystemExit) as e:
        render_py.add_code(sb, None)
    assert "pass --repo" in str(e.value)


def test_one_still_per_watch_out():
    s = watch_outs_section()
    times = render_py.still_times(s)
    starts = render_py.item_starts(s, 2)
    assert len(times) == 2
    assert starts[0] < times[0] < starts[1] < times[1] < 12


def recap_section(narration):
    return {"id": "recap", "title": "Recap", "durationSeconds": 12, "narration": narration,
            "content": {"points": ["One thing", "Another thing"], "next": "Read the code."}}


def test_recap_closing_card_follows_an_extra_sentence():
    s = recap_section("One thing matters. Another thing too. Now go read it.")
    starts = render_py.item_starts(s, 3)
    assert render_py.recap_close(s) == pytest.approx(starts[2])
    points, closing = render_py.still_times(s)
    assert starts[1] < points < starts[2] < closing < 12


def test_recap_closing_card_takes_the_last_seconds_without_one():
    s = recap_section("One thing matters. Another thing too.")
    assert render_py.recap_close(s) == pytest.approx(9.0)
    s["durationSeconds"] = 4.5  # too short for 3 s: the last point still gets 1.5 s
    assert render_py.recap_close(s) == pytest.approx(render_py.item_starts(s, 2)[1] + 1.5)


def test_recap_points_and_closing_card_follow_their_own_sentences():
    # 4 sentences, 2 points: the points take sentences 1 and 2, the closing card sentence 3
    s = recap_section("One thing matters. Another thing too. Now go read it. Then build something.")
    sentences = render_py.item_starts(s, 4)
    assert render_py.recap_close(s) == pytest.approx(sentences[2])
