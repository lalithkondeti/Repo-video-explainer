"""Shared helpers for the repo-explainer-video tests.

The skill lives in ../skills/repo-explainer-video. Its scripts use only the standard
library, so the tests import them directly. Run everything with:  python -m pytest
"""
import json
import os
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKILL = os.path.join(ROOT, "skills", "repo-explainer-video")
SCRIPTS = os.path.join(SKILL, "scripts")
EXAMPLES = os.path.join(ROOT, "examples")
sys.path.insert(0, SCRIPTS)


def write_files(root, files):
    """Create {relative path: text} under root."""
    for rel, text in files.items():
        path = os.path.join(root, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
    return str(root)


@pytest.fixture
def make_repo(tmp_path):
    """make_repo({path: text}) -> path of a new directory holding those files."""
    def make(files):
        return write_files(tmp_path / "repo", files)
    return make


def minimal_storyboard():
    """A small storyboard that passes validation (30 s, three sections)."""
    return {
        "version": 1,
        "repo": {"name": "demo", "tagline": "A demo project"},
        "settings": {"targetSeconds": 30, "captions": True, "narration": False},
        "sections": [
            {"id": "overview", "title": "Overview", "durationSeconds": 10,
             "narration": "Demo is a tiny project used in tests.",
             "content": {"summary": "A tiny project.", "problem": "Tests need data.", "audience": "Developers"}},
            {"id": "architecture", "title": "Architecture", "durationSeconds": 10,
             "narration": "The app calls the database layer.",
             "content": {"nodes": [{"id": "app", "label": "App", "path": "src/app.py"},
                                   {"id": "db", "label": "Database", "path": "src/db.py"}],
                         "edges": [{"from": "app", "to": "db", "label": "queries"}]}},
            {"id": "get-started", "title": "Get Started", "durationSeconds": 10,
             "narration": "Install it, then run the app.",
             "content": {"install": ["pip install -e ."], "run": ["python -m app"]}},
        ],
    }


def load_example(name):
    with open(os.path.join(EXAMPLES, name), encoding="utf-8") as f:
        return json.load(f)
