"""Tests for scripts/voiceover.py helpers that render.py's tests don't reach."""
import hashlib
import http.server
import os
import subprocess
import sys
import threading
import wave

import pytest
from conftest import SCRIPTS, SKILL

import voiceover


def test_sentence_split_matches_the_video():
    timing = open(os.path.join(SKILL, "assets", "remotion", "src", "timing.ts"), encoding="utf-8").read()
    assert "/" + voiceover.SPLIT.pattern + "/" in timing
    assert voiceover.sentences("  Run it: then test.  Done!  ") == ["Run it:", "then test.", "Done!"]
    assert voiceover.sentences("Serves localhost:3000 and v1.2 files.") == ["Serves localhost:3000 and v1.2 files."]


def test_write_wav_joins_sentences_with_a_pause(tmp_path):
    path = str(tmp_path / "a.wav")
    seconds, times = voiceover.write_wav(path, [b"\x01\x00" * 24000, b"\x01\x00" * 12000 + b"\x01"])
    assert seconds == 1.75 and times == [[0, 1], [1.25, 1.75]]
    with wave.open(path) as w:
        assert (w.getnchannels(), w.getsampwidth(), w.getframerate(), w.getnframes()) == (1, 2, 24000, 42000)


class FileHandler(http.server.BaseHTTPRequestHandler):
    files = {}

    def do_GET(self):
        data = self.files.get(self.path.lstrip("/"))
        self.send_response(200 if data is not None else 404)
        self.end_headers()
        self.wfile.write(data or b"")

    def log_message(self, *args):
        pass


@pytest.fixture
def model_server(monkeypatch):
    FileHandler.files = {"model.onnx": b"model bytes", "voices.bin": b"voice bytes"}
    server = http.server.HTTPServer(("127.0.0.1", 0), FileHandler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    monkeypatch.setattr(voiceover, "KOKORO_URL", f"http://127.0.0.1:{server.server_port}/")
    monkeypatch.setenv("NO_PROXY", "127.0.0.1")
    monkeypatch.delenv("KOKORO_MODEL_DIR", raising=False)
    yield FileHandler.files
    server.shutdown()


def test_model_is_downloaded_once_and_checked(tmp_path, monkeypatch, model_server):
    monkeypatch.setattr(voiceover, "KOKORO_FILES", {n: hashlib.sha256(d).hexdigest() for n, d in model_server.items()})
    folder = voiceover.kokoro_model(str(tmp_path))
    assert folder == str(tmp_path / "tts" / "kokoro")
    assert sorted(os.listdir(folder)) == ["model.onnx", "voices.bin"]
    model_server.clear()  # a second call must not download again
    assert voiceover.kokoro_model(str(tmp_path)) == folder


def test_corrupt_download_is_rejected(tmp_path, monkeypatch, model_server):
    monkeypatch.setattr(voiceover, "KOKORO_FILES", {"model.onnx": "0" * 64})
    with pytest.raises(RuntimeError, match="failed its checksum"):
        voiceover.kokoro_model(str(tmp_path))
    assert os.listdir(tmp_path / "tts" / "kokoro") == []


def test_say_writes_a_sample_into_a_new_folder(tmp_path):
    """The --say command, with a fake Kokoro that returns one second per sentence."""
    fake = tmp_path / "fake"
    fake.mkdir()
    (fake / "kokoro_onnx.py").write_text(
        "class Kokoro:\n"
        "    def __init__(self, *a): pass\n"
        "    def get_voices(self): return ['af_heart']\n"
        "    def create(self, text, **kw): return [0.0] * 24000, 24000\n")
    model = tmp_path / "model"
    model.mkdir()
    for name in voiceover.KOKORO_FILES:
        (model / name).write_text("")
    env = dict(os.environ, KOKORO_PYTHON=sys.executable, KOKORO_MODEL_DIR=str(model), PYTHONPATH=str(fake))
    out = tmp_path / "new" / "folder" / "sample.wav"
    r = subprocess.run([sys.executable, os.path.join(SCRIPTS, "voiceover.py"), "--say", "One. Two.", "-o", str(out)],
                       capture_output=True, text=True, env=env, cwd=tmp_path)
    assert r.returncode == 0, r.stderr
    assert r.stdout.strip() == f"{out} (2.2s)"
    with wave.open(str(out)) as w:
        assert w.getnframes() == 24000 * 2 + 6000


def test_python_candidates_try_plain_python_and_the_windows_launcher(monkeypatch):
    """On Windows `python3` can be too new for Kokoro while `python` or `py -3.11` works."""
    found = {"python": "/bin/python", "python3": "/bin/python3", "python3.12": "/bin/python3.12", "py": "/bin/py"}
    monkeypatch.setattr(voiceover.shutil, "which", lambda name: found.get(name))
    monkeypatch.setattr(voiceover.sys, "executable", "/bin/python3")

    class Done:
        stdout = "/win/Python311/python.exe\n"
    monkeypatch.setattr(voiceover.subprocess, "run", lambda *a, **k: Done())
    out = voiceover.python_candidates()
    assert out[0] == "/bin/python3"
    assert out.count("/bin/python3") == 1  # repeats are dropped
    assert "/bin/python3.12" in out and "/bin/python" in out and "/win/Python311/python.exe" in out
    assert out.index("/bin/python3.12") < out.index("/bin/python")


def test_python_candidates_survive_a_broken_launcher(monkeypatch):
    monkeypatch.setattr(voiceover.shutil, "which", lambda name: "/bin/py" if name == "py" else None)
    monkeypatch.setattr(voiceover.sys, "executable", "/bin/python3")

    def boom(*a, **k):
        raise OSError("no launcher")
    monkeypatch.setattr(voiceover.subprocess, "run", boom)
    assert voiceover.python_candidates() == ["/bin/python3"]


def test_a_changed_api_address_is_announced(monkeypatch, capsys):
    monkeypatch.delenv("OPENAI_BASE_URL", raising=False)
    assert voiceover.api_base("OPENAI_BASE_URL", "https://api.openai.com/v1") == "https://api.openai.com/v1"
    assert capsys.readouterr().err == ""
    monkeypatch.setenv("OPENAI_BASE_URL", "http://localhost:9/v1/")
    assert voiceover.api_base("OPENAI_BASE_URL", "https://api.openai.com/v1") == "http://localhost:9/v1"
    assert "WARNING" in capsys.readouterr().err
