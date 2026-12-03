"""Tests for scripts/render.py without a browser.

Remotion needs a headless Chrome, which is too heavy for unit tests. These tests put
fake `node`, `npm` and `npx` commands first on PATH: the fake `npx remotion render`
writes a real (blank) MP4 of the right length with ffmpeg, so everything render.py
does around Remotion runs for real: validation, work directory setup, the dependency
cache, the props file, the voiceover fallback, duration checks and frame extraction.
The real render is checked by the GitHub Actions workflow.
"""
import http.server
import json
import os
import shutil
import subprocess
import sys
import threading

import pytest
from conftest import SCRIPTS, minimal_storyboard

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
    e.pop("OPENAI_API_KEY", None)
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


def test_full_run_with_frames(tmp_path, env):
    r, out = render(tmp_path, env, None, "--frames")
    assert r.returncode == 0, r.stdout + r.stderr
    assert out.exists() and abs(probe_seconds(out) - 30) < 0.2
    assert "done:" in r.stdout and "target 30s" in r.stdout
    frames = sorted(os.listdir(out.parent / "frames"))
    assert frames == ["01-overview.png", "02-architecture.png", "03-get-started.png", "contact-sheet.png"]
    sheet = subprocess.run([FFPROBE, "-v", "error", "-show_entries", "stream=width,height", "-of", "csv=p=0",
                            str(out.parent / "frames" / "contact-sheet.png")], capture_output=True, text=True)
    assert sheet.stdout.strip() == "1920,360"  # three 640x360 tiles in one row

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


def test_narration_without_key_falls_back_to_captions(tmp_path, env):
    sb = minimal_storyboard()
    sb["settings"]["narration"] = True
    r, out = render(tmp_path, env, sb)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "WARNING: narration is on but OPENAI_API_KEY is not set" in r.stdout
    props = json.loads((env[2] / "props.json").read_text())
    assert all("audio" not in s for s in props["sections"])


class SpeechHandler(http.server.BaseHTTPRequestHandler):
    """Mock of POST /audio/speech: returns an MP3 whose length is set per test."""
    mp3 = b""
    requests = []

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        SpeechHandler.requests.append((self.path, self.headers["Authorization"], body))
        self.send_response(200)
        self.send_header("Content-Type", "audio/mpeg")
        self.end_headers()
        self.wfile.write(SpeechHandler.mp3)

    def log_message(self, *args):
        pass


@pytest.fixture
def speech_server(tmp_path):
    mp3 = tmp_path / "voice.mp3"
    subprocess.run([FFMPEG, "-v", "error", "-y", "-f", "lavfi", "-i", "sine=frequency=440:duration=12",
                    "-q:a", "9", str(mp3)], check=True)
    SpeechHandler.mp3 = mp3.read_bytes()
    SpeechHandler.requests = []
    server = http.server.HTTPServer(("127.0.0.1", 0), SpeechHandler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_port}/v1"
    server.shutdown()


def test_narration_with_mock_tts(tmp_path, env, speech_server):
    sb = minimal_storyboard()
    sb["settings"]["narration"] = True
    env[0].update(OPENAI_API_KEY="test-key", OPENAI_BASE_URL=speech_server, NO_PROXY="127.0.0.1")
    r, out = render(tmp_path, env, sb)
    assert r.returncode == 0, r.stdout + r.stderr
    assert len(SpeechHandler.requests) == 3
    path, auth, body = SpeechHandler.requests[0]
    assert path == "/v1/audio/speech" and auth == "Bearer test-key"
    assert body["input"] == sb["sections"][0]["narration"]

    props = json.loads((env[2] / "props.json").read_text())
    for i, s in enumerate(props["sections"]):
        assert s["audio"] == f"narration/{i + 1:02d}-{s['id']}.mp3"
        assert (env[2] / "public" / s["audio"]).exists()
        assert abs(s["audioSeconds"] - 12) < 0.2
        assert s["durationSeconds"] >= 12.5  # 10 s sections were lengthened to fit the voice
    assert "voiceover is 12.0s; section extended" in r.stdout
    assert abs(probe_seconds(out) - sum(s["durationSeconds"] for s in props["sections"])) < 0.2


def test_tts_failure_falls_back_to_captions(tmp_path, env):
    sb = minimal_storyboard()
    sb["settings"]["narration"] = True
    env[0].update(OPENAI_API_KEY="test-key", OPENAI_BASE_URL="http://127.0.0.1:9/v1", NO_PROXY="127.0.0.1")
    r, _ = render(tmp_path, env, sb)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "WARNING: voiceover failed" in r.stdout
    props = json.loads((env[2] / "props.json").read_text())
    assert all("audio" not in s for s in props["sections"])
