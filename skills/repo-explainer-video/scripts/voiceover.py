#!/usr/bin/env python3
"""Make a voiceover: one WAV per section, with the start and end of every sentence.

Providers:
  kokoro      default. Free, runs locally, no API key. Kokoro-82M (Apache 2.0) through
              kokoro-onnx (MIT). The first use creates a private Python environment and
              downloads the model (about 350 MB) into the render cache.
  openai      OpenAI speech API (gpt-4o-mini-tts). Needs OPENAI_API_KEY.
  elevenlabs  ElevenLabs (eleven_multilingual_v2). Needs ELEVENLABS_API_KEY.

render.py calls make_voiceover(). To hear a voice before rendering:
    python voiceover.py --say "Hello from the explainer." -o hello.wav [--tts kokoro] [--voice af_heart]

Each sentence is spoken separately and joined with a short pause, so captions can
switch exactly when the voice moves to the next sentence. Sentences are split with
the same rule as assets/remotion/src/Captions.tsx.
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.parse
import urllib.request
import wave
from array import array

RATE = 24000  # every provider is asked for 24 kHz, 16-bit mono PCM
GAP = 0.25  # pause between sentences, seconds
SPLIT = re.compile(r"(?<=[.!?;:])\s+")  # keep in sync with assets/remotion/src/timing.ts

DEFAULT_VOICE = {"kokoro": "af_heart", "openai": "alloy", "elevenlabs": "21m00Tcm4TlvDq8ikWAM"}
KOKORO_PIN = "kokoro-onnx==0.6.1"
KOKORO_URL = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/"
KOKORO_FILES = {
    "kokoro-v1.0.onnx": "7d5df8ecf7d4b1878015a32686053fd0eebe2bc377234608764cc0ef3636a6c5",
    "voices-v1.0.bin": "bca610b8308e8d99f32e6fe4197e7ec01679264efed0cac9140fe9c29f1fbf7d",
}


def log(msg):
    print(f"[voice] {msg}", file=sys.stderr, flush=True)


def sentences(text):
    return SPLIT.split(text.strip())


def write_wav(path, pcm_parts, rate=RATE):
    """Join 16-bit PCM sentences with pauses into a WAV. Returns (seconds, [[start, end], ...])."""
    gap = b"\0\0" * int(GAP * rate)
    out, times, t = [], [], 0.0
    for i, pcm in enumerate(pcm_parts):
        pcm = pcm[: len(pcm) // 2 * 2]
        if i:
            out.append(gap)
            t += len(gap) / 2 / rate
        length = len(pcm) / 2 / rate
        times.append([round(t, 3), round(t + length, 3)])
        out.append(pcm)
        t += length
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(b"".join(out))
    return round(t, 3), times


def post(url, headers, body, timeout=120):
    req = urllib.request.Request(url, data=json.dumps(body).encode(), method="POST",
                                 headers={**headers, "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        data = resp.read()
    if not data:
        raise RuntimeError("empty audio response")
    return data


def api_base(var, default):
    """The API address for a provider. $OPENAI_BASE_URL / $ELEVENLABS_BASE_URL can point it
    elsewhere (a proxy or a test server), but the key and the narration text go to that
    address, so say so on stderr whenever it isn't the provider's own."""
    base = os.environ.get(var, default).rstrip("/")
    if base != default:
        log(f"WARNING: {var} is set; your API key and the narration text go to {base}")
    return base


def openai_pcm(text, voice):
    key = os.environ.get("OPENAI_API_KEY")
    if not key:
        raise RuntimeError("OPENAI_API_KEY is not set")
    base = api_base("OPENAI_BASE_URL", "https://api.openai.com/v1")
    body = {"model": "gpt-4o-mini-tts", "voice": voice, "input": text, "response_format": "pcm"}
    return post(base + "/audio/speech", {"Authorization": f"Bearer {key}"}, body)


def elevenlabs_pcm(text, voice):
    key = os.environ.get("ELEVENLABS_API_KEY")
    if not key:
        raise RuntimeError("ELEVENLABS_API_KEY is not set")
    base = api_base("ELEVENLABS_BASE_URL", "https://api.elevenlabs.io/v1")
    url = f"{base}/text-to-speech/{urllib.parse.quote(voice, safe='')}?output_format=pcm_{RATE}"
    return post(url, {"xi-api-key": key}, {"text": text, "model_id": "eleven_multilingual_v2"})


# --- Kokoro: runs in its own environment, because it needs Python 3.10-3.13 ---------------

def python_ok(exe):
    code = "import sys; print(int((3, 10) <= sys.version_info[:2] < (3, 14)))"
    try:
        return subprocess.run([exe, "-c", code], capture_output=True, text=True, timeout=30).stdout.strip() == "1"
    except (OSError, subprocess.SubprocessError):
        return False


def python_candidates():
    """Pythons to try for Kokoro: this one, then python3.13 ... python3.10, then plain `python`
    and `python3` (on Windows `python3` may be a newer version than Kokoro supports, while
    `python` is an older one that works), then the Windows launcher (`py -3.13` ... `py -3.10`)."""
    found = [sys.executable] + [shutil.which(f"python3.{m}") for m in (13, 12, 11, 10)]
    found += [shutil.which("python"), shutil.which("python3")]
    launcher = shutil.which("py")
    if launcher:
        for m in (13, 12, 11, 10):
            try:
                out = subprocess.run([launcher, f"-3.{m}", "-c", "import sys; print(sys.executable)"],
                                     capture_output=True, text=True, timeout=30).stdout.strip()
            except (OSError, subprocess.SubprocessError):
                continue
            if out:
                found.append(out.splitlines()[-1])
    seen, keys = [], set()
    for exe in found:  # drop empties and repeats (Windows paths differ only in case), keep the order
        if exe and os.path.normcase(exe) not in keys:
            keys.add(os.path.normcase(exe))
            seen.append(exe)
    return seen


def kokoro_python(cache):
    """Path to a Python that can import kokoro_onnx, creating a private venv on first use."""
    if os.environ.get("KOKORO_PYTHON"):
        return os.environ["KOKORO_PYTHON"]
    venv = os.path.join(cache, "tts", "venv")
    exe = os.path.join(venv, "Scripts", "python.exe") if os.name == "nt" else os.path.join(venv, "bin", "python")
    stamp = os.path.join(venv, ".installed")
    if os.path.exists(stamp) and open(stamp).read() == KOKORO_PIN and os.path.exists(exe):
        return exe
    base = next((n for n in python_candidates() if python_ok(n)), None)
    if not base:
        raise RuntimeError("Kokoro needs Python 3.10-3.13 and none was found; install one, "
                           "or use --tts openai or --tts elevenlabs with your own key")
    log(f"setting up Kokoro in {venv} (first run only)...")
    shutil.rmtree(venv, ignore_errors=True)
    subprocess.run([base, "-m", "venv", venv], check=True)
    subprocess.run([exe, "-m", "pip", "install", "--quiet", "--disable-pip-version-check", KOKORO_PIN], check=True)
    with open(stamp, "w") as f:
        f.write(KOKORO_PIN)
    return exe


def kokoro_model(cache):
    """Directory holding the Kokoro model and voices, downloading and checking them once."""
    folder = os.environ.get("KOKORO_MODEL_DIR") or os.path.join(cache, "tts", "kokoro")
    os.makedirs(folder, exist_ok=True)
    for name, sha in KOKORO_FILES.items():
        path = os.path.join(folder, name)
        if os.path.exists(path):
            continue
        log(f"downloading {name} (first run only)...")
        digest, part = hashlib.sha256(), path + ".part"
        with urllib.request.urlopen(KOKORO_URL + name, timeout=60) as resp, open(part, "wb") as f:
            for block in iter(lambda: resp.read(1 << 20), b""):
                digest.update(block)
                f.write(block)
        if digest.hexdigest() != sha:
            os.remove(part)
            raise RuntimeError(f"{name} failed its checksum; try again")
        os.replace(part, path)
    return folder


def kokoro_worker(jobs_path):
    """Runs inside the Kokoro environment: speaks every job and prints the timings as JSON."""
    from kokoro_onnx import Kokoro

    with open(jobs_path, encoding="utf-8") as f:
        spec = json.load(f)
    folder, voice = spec["model"], spec["voice"]
    tts = Kokoro(os.path.join(folder, "kokoro-v1.0.onnx"), os.path.join(folder, "voices-v1.0.bin"))
    if voice not in tts.get_voices():
        raise SystemExit(f"unknown Kokoro voice {voice!r}; choose one of: {', '.join(sorted(tts.get_voices()))}")
    lang = "en-gb" if voice.startswith("b") else "en-us"
    results = []
    for job in spec["jobs"]:
        parts, rate = [], RATE
        for text in job["sentences"]:
            samples, rate = tts.create(text, voice=voice, speed=spec.get("speed", 1.0), lang=lang)
            parts.append(array("h", (int(max(-1.0, min(1.0, float(x))) * 32767) for x in samples)).tobytes())
        seconds, times = write_wav(job["out"], parts, rate)
        results.append({"seconds": seconds, "times": times})
    print(json.dumps(results))


def kokoro_voiceover(texts, paths, voice, cache):
    exe = kokoro_python(cache)
    spec = {"model": kokoro_model(cache), "voice": voice,
            "jobs": [{"sentences": sentences(t), "out": paths[i]} for i, t in enumerate(texts)]}
    fd, jobs = tempfile.mkstemp(suffix=".json")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(spec, f)
    try:
        result = subprocess.run([exe, os.path.abspath(__file__), "--kokoro-worker", jobs], capture_output=True, text=True)
    finally:
        os.remove(jobs)
    if result.returncode != 0:
        lines = (result.stderr.strip() or result.stdout.strip() or "no output").splitlines()
        raise RuntimeError(f"Kokoro failed: {lines[-1]}")
    return json.loads(result.stdout.strip().splitlines()[-1])


def make_voiceover(texts, paths, tts="kokoro", voice=None, cache="."):
    """Speak each text into the WAV at the same index of paths. Returns [{seconds, times}, ...]."""
    voice = voice or DEFAULT_VOICE[tts]
    for path in paths:
        os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    if tts == "kokoro":
        return kokoro_voiceover(texts, paths, voice, cache)
    speak = {"openai": openai_pcm, "elevenlabs": elevenlabs_pcm}[tts]
    results = []
    for i, text in enumerate(texts):
        log(f"{tts} {i + 1}/{len(texts)}")
        seconds, times = write_wav(paths[i], [speak(s, voice) for s in sentences(text)])
        results.append({"seconds": seconds, "times": times})
    return results


def main():
    if len(sys.argv) == 3 and sys.argv[1] == "--kokoro-worker":
        return kokoro_worker(sys.argv[2])
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--say", required=True, help="text to speak")
    ap.add_argument("-o", "--output", default="voice-sample.wav")
    ap.add_argument("--tts", choices=sorted(DEFAULT_VOICE), default="kokoro")
    ap.add_argument("--voice", help="voice name or id (default: %s)" % ", ".join(f"{k} {v}" for k, v in DEFAULT_VOICE.items()))
    ap.add_argument("--cache", default=os.path.join(os.path.expanduser("~"), ".cache", "repo-explainer-video"))
    args = ap.parse_args()
    out = os.path.abspath(args.output)
    try:
        [r] = make_voiceover([args.say], [out], args.tts, args.voice, args.cache)
    except Exception as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    print(f"{out} ({r['seconds']:.1f}s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
