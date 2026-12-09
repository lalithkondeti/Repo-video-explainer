"""Tests for scripts/validate_storyboard.py."""
import copy
import json
import os
import subprocess
import sys

import pytest
from conftest import EXAMPLES, SCRIPTS, SKILL, load_example, minimal_storyboard, write_files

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
    assert r.returncode == 0 and r.stdout.startswith("OK: quick video, 3 sections")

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
    assert os.path.isfile(os.path.join(SKILL, "SKILL.md"))


# --- quick and deep modes, captions, code excerpts and the new sections -------------------

def code_storyboard(code, mode="quick"):
    """minimal_storyboard plus a how-it-works step that shows code."""
    sb = minimal_storyboard()
    sb["settings"].update(targetSeconds=40, mode=mode)
    sb["sections"].insert(2, {
        "id": "how-it-works", "title": "How It Works", "durationSeconds": 10,
        "narration": "The app loads its settings.",
        "content": {"flow": "Starting up", "steps": [{"label": "Load settings", "why": "One place for config", "code": code},
                                                    {"label": "Serve"}]}})
    return sb


@pytest.fixture
def code_repo(tmp_path):
    return write_files(tmp_path / "code", {
        "src/app.py": "".join(f"line_{n} = {n}\n" for n in range(1, 31)),
        "src/db.py": "",
        "src/blank.py": "x = 1\n\n\n\n",
    })


def test_code_step_inside_the_file_is_valid(code_repo):
    sb = code_storyboard({"path": "src/app.py", "from": 3, "to": 14, "focus": [5, 7]})
    assert errors_for(sb, code_repo) == []


@pytest.mark.parametrize("code,needle", [
    ({"path": "src/app.py", "from": 9, "to": 3}, "is before 'from'"),
    ({"path": "src/app.py", "from": 1, "to": 17}, "17 lines; show at most 16"),
    ({"path": "src/app.py", "from": 3, "to": 10, "focus": [2, 4]}, "must be inside 3-10"),
    ({"path": "src/app.py", "from": 3, "to": 10, "focus": [6, 5]}, "must be inside 3-10"),
    ({"path": "src/app.py", "from": 25, "to": 35}, "has 30 lines; 25-35 is past the end"),
    ({"path": "src/blank.py", "from": 2, "to": 4}, "are blank"),
    ({"path": "src/nope.py", "from": 1, "to": 3}, "'src/nope.py' does not exist"),
])
def test_bad_code_ranges_are_reported(code_repo, code, needle):
    errors = errors_for(code_storyboard(code), code_repo)
    assert any(needle in e for e in errors), errors


def test_binary_file_is_not_shown_as_code(code_repo):
    with open(os.path.join(code_repo, "src", "logo.png"), "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n\x00\x00\xff\xfe" * 20)
    errors = errors_for(code_storyboard({"path": "src/logo.png", "from": 1, "to": 2}), code_repo)
    assert any("is not a text file" in e for e in errors), errors


def test_code_must_be_whole_line_numbers():
    errors = errors_for(code_storyboard({"path": "src/app.py", "from": 1.5, "to": 3}))
    assert any("must be a whole number" in e for e in errors), errors


def test_caption_sentences_must_fit_two_lines():
    long = "This sentence keeps going and going with many small words, so many that it cannot fit on the two caption lines a viewer can read at once."
    sb = mutate(lambda sb: sb["sections"][0].update(narration=long))
    errors = errors_for(sb)
    assert any("sentence too long for a caption" in e for e in errors), errors
    sb["settings"]["captions"] = False  # without captions only the pace matters
    assert errors_for(sb) == []


def test_quick_video_is_at_most_three_minutes():
    sb = mutate(lambda sb: sb["settings"].update(targetSeconds=300))
    errors = errors_for(sb)
    assert any("a quick video is 30-180s long" in e and "set settings.mode to \"deep\"" in e for e in errors), errors


def test_deep_video_is_at_least_four_minutes():
    sb = mutate(lambda sb: sb["settings"].update(mode="deep"))
    assert any("a deep video is 240-600s long" in e for e in errors_for(sb))


def test_quick_sections_are_at_most_forty_seconds():
    sb = mutate(lambda sb: (sb["settings"].update(targetSeconds=60), sb["sections"][0].update(durationSeconds=40.5),
                            sb["sections"][1].update(durationSeconds=9.5), sb["sections"][2].update(durationSeconds=10)))
    assert any("longer than the 40s a quick video allows" in e for e in errors_for(sb))


def deep_storyboard(flows=2):
    sb = minimal_storyboard()
    sb["settings"].update(targetSeconds=240, mode="deep")
    sb["sections"][0]["durationSeconds"] = 60
    sb["sections"][1]["durationSeconds"] = 60
    for k in range(flows):
        sb["sections"].insert(2 + k, {
            "id": "how-it-works", "title": f"Flow {k + 1}", "durationSeconds": 50 / flows,
            "narration": "First this happens. Then that happens.",
            "content": {"flow": f"Flow {k + 1}", "steps": [{"label": "First"}, {"label": "Then"}]}})
    sb["sections"][-1]["durationSeconds"] = 70
    return sb


def test_deep_video_traces_up_to_three_flows():
    assert errors_for(deep_storyboard(3)) == []
    assert any("traces at most 3 flow(s)" in e for e in errors_for(deep_storyboard(4)))
    quick = deep_storyboard(2)
    quick["settings"].update(mode="quick", targetSeconds=180)
    for s in quick["sections"]:
        s["durationSeconds"] = 180 / len(quick["sections"])
    assert any("a quick video traces at most 1 flow(s)" in e for e in errors_for(quick))


def test_new_sections_are_valid_and_checked(demo_repo):
    sb = deep_storyboard(1)
    sb["sections"][3:3] = [
        {"id": "design-choices", "title": "Design Choices", "durationSeconds": 10, "narration": "One. Two.",
         "content": {"choices": [{"choice": "A", "why": "Because", "tradeoff": "Cost"}, {"choice": "B", "why": "Also"}]}},
    ]
    sb["sections"][2:2] = [
        {"id": "data-model", "title": "Data Model", "durationSeconds": 10, "narration": "Users own posts.",
         "content": {"entities": [{"id": "user", "name": "User", "path": "src/db.py", "fields": [{"name": "id", "type": "int", "key": True}]},
                                  {"id": "post", "name": "Post", "fields": [{"name": "author"}]}],
                     "relations": [{"from": "post", "to": "user", "label": "author"}]}},
    ]
    sb["sections"].append({"id": "changes", "title": "Where to Start", "durationSeconds": 10, "narration": "Edit the app. Edit the db.",
                           "content": {"items": [{"goal": "Change the app", "path": "src/app.py"},
                                                 {"goal": "Change the db", "path": "src/db.py", "hint": "tables"}]}})
    sb["sections"][-2]["durationSeconds"] = 40
    assert errors_for(sb, demo_repo) == []
    sb["sections"][2]["content"]["relations"].append({"from": "post", "to": "comment"})
    sb["sections"][-1]["content"]["items"][0]["path"] = "src/gone.py"
    errors = errors_for(sb, demo_repo)
    assert any("'comment' is not an entity id" in e for e in errors), errors
    assert any("'src/gone.py' does not exist" in e for e in errors), errors


def test_split_patterns_agree():
    import render
    import voiceover
    assert vs.SPLIT.pattern == voiceover.SPLIT.pattern == render.SPLIT.pattern


def watch_and_recap_storyboard():
    """The minimal storyboard with design choices, watch-outs and a recap, in order."""
    sb = minimal_storyboard()
    sb["settings"]["targetSeconds"] = 60
    sb["sections"][2:2] = [
        {"id": "design-choices", "title": "Design Choices", "durationSeconds": 10, "narration": "Plain files. One process.",
         "content": {"choices": [
             {"choice": "Plain files", "why": "No setup", "code": {"path": "src/db.py", "from": 1, "to": 2}},
             {"choice": "One process", "why": "Simple to run"}]}},
        {"id": "watch-outs", "title": "Watch Outs", "durationSeconds": 10, "narration": "Writes can race. Errors are swallowed.",
         "content": {"items": [
             {"issue": "Writes can race", "impact": "Two writers can lose an update.", "fix": "Take a file lock.",
              "code": {"path": "src/db.py", "from": 2, "to": 3, "focus": [3, 3]}},
             {"issue": "Errors are swallowed", "impact": "A failed write looks like success."}]}},
    ]
    sb["sections"].append({"id": "recap", "title": "Recap", "durationSeconds": 10, "narration": "The app is small. The db is a file. Go read it.",
                           "content": {"points": ["The app is small", "The db is a file"], "next": "Start in src/app.py.",
                                       "link": "https://github.com/demo/demo"}})
    return sb


@pytest.fixture
def small_repo(tmp_path):
    return write_files(tmp_path / "small", {"src/app.py": "print(1)\n", "src/db.py": "import json\ndef save(x):\n    open('db').write(x)\n"})


def test_watch_outs_and_recap_are_valid(small_repo):
    assert errors_for(watch_and_recap_storyboard(), small_repo) == []


def test_watch_outs_and_recap_follow_the_order():
    sb = watch_and_recap_storyboard()
    sb["sections"].insert(0, sb["sections"].pop())  # recap first
    assert any("must follow this order" in e for e in errors_for(sb))
    sb = watch_and_recap_storyboard()
    sb["sections"][2], sb["sections"][3] = sb["sections"][3], sb["sections"][2]  # watch-outs before design-choices
    assert any("must follow this order" in e for e in errors_for(sb))


@pytest.mark.parametrize("change,needle", [
    (lambda sb: sb["sections"][3]["content"]["items"][0].update(code={"path": "src/db.py", "from": 2, "to": 9}), "has 3 lines"),
    (lambda sb: sb["sections"][3]["content"]["items"][0].update(code={"path": "src/gone.py", "from": 1, "to": 2}), "'src/gone.py' does not exist"),
    (lambda sb: sb["sections"][2]["content"]["choices"][0]["code"].update(to=99), "has 3 lines"),
    (lambda sb: sb["sections"][3]["content"]["items"][0].update(issue="x" * 60), "max 48"),
    (lambda sb: sb["sections"][3]["content"].update(items=[]), "at least 1"),
    (lambda sb: sb["sections"][-1]["content"].update(points=["only one"]), "at least 2"),
    (lambda sb: sb["sections"][-1]["content"].update(link="http://example.com/x"), "link"),
    (lambda sb: sb["sections"][-1]["content"].update(link="https://user@example.com/x"), "link"),
])
def test_watch_outs_and_recap_are_checked(small_repo, change, needle):
    sb = watch_and_recap_storyboard()
    change(sb)
    errors = errors_for(sb, small_repo)
    assert any(needle in e for e in errors), errors


def test_code_is_not_read_through_a_symlink(tmp_path):
    outside = tmp_path / "outside.txt"
    outside.write_text("secret\n", encoding="utf-8")
    link = tmp_path / "link.py"
    try:
        os.symlink(str(outside), str(link))
    except (OSError, NotImplementedError, AttributeError):
        pytest.skip("this system can't create symbolic links")
    assert vs.read_lines(str(link)) is False
    assert vs.read_lines(str(outside)) == ["secret"]
