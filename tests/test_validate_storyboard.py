"""Tests for scripts/validate_storyboard.py."""
import copy
import json
import os
import subprocess
import sys

import pytest
from conftest import EXAMPLES, ROOT, SCRIPTS, load_example, minimal_storyboard, write_files

import validate_storyboard as vs

EXAMPLE_FILES = sorted(f for f in os.listdir(EXAMPLES) if f.endswith("-storyboard.json"))


@pytest.fixture
def demo_repo(tmp_path):
    return write_files(tmp_path / "demo", {"src/app.py": "", "src/db.py": ""})


def errors_for(sb, repo=None):
    return vs.validate(sb, repo)


def test_minimal_storyboard_is_valid(demo_repo):
    assert errors_for(minimal_storyboard(), demo_repo) == []


@pytest.mark.parametrize("name", EXAMPLE_FILES)
def test_examples_pass_schema_and_semantic_checks(name):
    assert errors_for(load_example(name)) == []


def test_schema_file_is_valid_json_schema():
    """Cross-check the hand-written validator against the reference jsonschema library."""
    jsonschema = pytest.importorskip("jsonschema")
    with open(vs.SCHEMA_PATH, encoding="utf-8") as f:
        schema = json.load(f)
    jsonschema.Draft202012Validator.check_schema(schema)
    for name in EXAMPLE_FILES:
        jsonschema.validate(load_example(name), schema)
    jsonschema.validate(minimal_storyboard(), schema)


def mutate(fn):
    sb = minimal_storyboard()
    fn(sb)
    return sb


@pytest.mark.parametrize("change,needle", [
    (lambda sb: sb.pop("repo"), "missing required field 'repo'"),
    (lambda sb: sb["settings"].update(targetSeconds=10), "below the minimum 30"),
    (lambda sb: sb["sections"][0].update(id="intro"), "is not a section id"),
    (lambda sb: sb["sections"][0]["content"].update(extra="x"), "unknown field 'extra'"),
    (lambda sb: sb["sections"][0]["content"].update(summary="x" * 200), "max 140"),
    (lambda sb: sb["sections"][0].update(title=""), "must not be empty"),
    (lambda sb: sb["sections"][0].update(durationSeconds="10"), "must be a number"),
    (lambda sb: sb["sections"][0].update(durationSeconds=True), "must be a number"),
    (lambda sb: sb["sections"].reverse(), "must follow this order"),
    (lambda sb: sb["sections"].append(copy.deepcopy(sb["sections"][0])), "only once"),
    (lambda sb: sb["sections"][0].update(durationSeconds=40), "durations add up to 60s"),
    (lambda sb: sb["sections"][0].update(narration="word " * 40), "narration has 40 words"),
    (lambda sb: sb["sections"][1]["content"]["edges"].append({"from": "app", "to": "web"}), "'web' is not a node id"),
    (lambda sb: sb["sections"][1]["content"]["edges"].append({"from": "app", "to": "app"}), "cannot point to itself"),
    (lambda sb: sb["sections"][1]["content"]["edges"].append({"from": "app", "to": "db"}), "duplicate edge"),
    (lambda sb: sb["sections"][1]["content"]["nodes"].append({"id": "app", "label": "Again"}), "node ids must be unique"),
    (lambda sb: sb["sections"][1]["content"]["nodes"][0].update(id="App!"), "does not match pattern"),
    (lambda sb: sb["sections"][1]["content"]["nodes"][0].update(path="/etc/passwd"), "does not match pattern"),
    (lambda sb: sb["sections"][1]["content"]["nodes"][0].update(path="../x"), "does not match pattern"),
    (lambda sb: sb["sections"][2].update(content={}), "at least one install, run or test command"),
])
def test_invalid_storyboards_are_reported(change, needle):
    errors = errors_for(mutate(change))
    assert errors, "expected the change to be rejected"
    assert any(needle in e for e in errors), errors


def test_duration_within_ten_percent_is_accepted():
    # 30 s target, sections add up to 33 s: exactly 10% over is allowed.
    sb = mutate(lambda sb: sb["sections"][0].update(durationSeconds=13))
    assert errors_for(sb) == []


def test_missing_repo_path_is_reported(demo_repo):
    sb = mutate(lambda sb: sb["sections"][1]["content"]["nodes"][1].update(path="src/nope.py"))
    errors = errors_for(sb, demo_repo)
    assert any("'src/nope.py' does not exist" in e for e in errors)


def test_directory_paths_with_trailing_slash(demo_repo):
    sb = mutate(lambda sb: sb["sections"][1]["content"]["nodes"][1].update(path="src/"))
    assert errors_for(sb, demo_repo) == []


def run_cli(*args):
    return subprocess.run([sys.executable, os.path.join(SCRIPTS, "validate_storyboard.py"), *args],
                          capture_output=True, text=True)


def test_cli_ok_and_invalid(tmp_path, demo_repo):
    good = tmp_path / "good.json"
    good.write_text(json.dumps(minimal_storyboard()))
    r = run_cli(str(good), "--repo", demo_repo)
    assert r.returncode == 0 and r.stdout.startswith("OK: 3 sections")

    bad = tmp_path / "bad.json"
    bad.write_text(json.dumps(mutate(lambda sb: sb["sections"].reverse())))
    r = run_cli(str(bad))
    assert r.returncode == 1 and "INVALID" in r.stdout


def test_cli_unreadable_input(tmp_path):
    bad = tmp_path / "broken.json"
    bad.write_text("{not json")
    r = run_cli(str(bad))
    assert r.returncode == 1 and "cannot read" in r.stdout
    r = run_cli(str(tmp_path / "missing.json"))
    assert r.returncode == 1
    good = tmp_path / "good.json"
    good.write_text(json.dumps(minimal_storyboard()))
    r = run_cli(str(good), "--repo", str(tmp_path / "no-such-dir"))
    assert r.returncode == 1 and "not a directory" in r.stdout


def test_section_order_constant_matches_schema():
    with open(vs.SCHEMA_PATH, encoding="utf-8") as f:
        schema = json.load(f)
    ids = []
    for ref in schema["properties"]["sections"]["items"]["oneOf"]:
        name = ref["$ref"].split("/")[-1]
        ids.append(schema["$defs"][name]["properties"]["id"]["const"])
    assert sorted(ids) == sorted(vs.SECTION_ORDER)


def test_root_path():
    assert os.path.isfile(os.path.join(ROOT, "SKILL.md"))
