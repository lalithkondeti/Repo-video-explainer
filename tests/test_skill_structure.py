"""Checks that the repo and the skill are laid out the way Claude Code expects, and
that the pieces that must agree with each other (Python, schema, TypeScript) do."""
import json
import os
import re

import pytest
import subprocess

from conftest import ROOT, SKILL

import render
import validate_storyboard as vs


def read(rel, base=SKILL):
    """A file of the skill, or of the repo with base=ROOT."""
    with open(os.path.join(base, rel), encoding="utf-8") as f:
        return f.read()


def frontmatter():
    text = read("SKILL.md")
    m = re.match(r"^---\n(.*?)\n---\n", text, re.S)
    assert m, "SKILL.md must start with a --- frontmatter block"
    fields = {}
    for line in m.group(1).splitlines():
        key, _, value = line.partition(":")
        fields[key.strip()] = value.strip()
    return fields, text[m.end():]


def test_frontmatter_name_and_description():
    fields, body = frontmatter()
    # Same rules as quick_validate.py in anthropics/skills (skill-creator).
    assert {"name", "description"} <= set(fields)
    assert set(fields) <= {"name", "description", "license", "allowed-tools", "metadata", "compatibility"}
    assert len(fields.get("compatibility", "")) <= 500
    # Claude skill rules: lowercase letters, digits and hyphens, at most 64 characters.
    assert re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", fields["name"]) and len(fields["name"]) <= 64
    assert fields["name"] == "repo-explainer-video"
    desc = fields["description"]
    assert 50 <= len(desc) <= 1024
    assert "<" not in desc and ">" not in desc  # no XML-like tags
    assert "Use when" in desc  # says when Claude should pick the skill
    assert len(body.splitlines()) < 500  # keep SKILL.md short; details live in references/


def test_frontmatter_is_valid_yaml():
    yaml = pytest.importorskip("yaml")
    text = read("SKILL.md")
    data = yaml.safe_load(re.match(r"^---\n(.*?)\n---", text, re.S).group(1))
    assert isinstance(data, dict) and isinstance(data["description"], str)
    assert data == frontmatter()[0]


@pytest.mark.parametrize("doc, base, dirs", [
    ("SKILL.md", SKILL, "scripts|references|assets"),
    ("references/section-guide.md", SKILL, "scripts|references|assets"),
    ("README.md", ROOT, "skills|examples|tests|\\.claude-plugin|\\.github"),
])
def test_paths_mentioned_in_docs_exist(doc, base, dirs):
    text = read(doc, base)
    found = re.findall(r"(?:`|\]\(|\$\{CLAUDE_SKILL_DIR\}/)((?:%s)/[\w./-]*)" % dirs, text)
    paths = {p.rstrip("/.") for p in found}
    assert paths, "expected the doc to point at files"
    for p in paths:
        assert os.path.exists(os.path.join(base, p)), f"{doc} mentions {p}, which does not exist"


def test_skill_md_runs_scripts_from_the_skill_dir():
    """Commands must work from any working directory, so they use ${CLAUDE_SKILL_DIR}."""
    commands = re.findall(r"^python3? (.+)$", read("SKILL.md"), re.M)
    assert commands
    for cmd in commands:
        assert cmd.startswith('"${CLAUDE_SKILL_DIR}/scripts/'), cmd


def tracked(path=""):
    out = subprocess.run(["git", "ls-files", *([path] if path else [])], cwd=ROOT, capture_output=True, text=True)
    if out.returncode != 0 or not out.stdout:
        pytest.skip("not a git checkout")
    return out.stdout.split()


def test_top_level_stays_clean():
    top = {p.split("/")[0] for p in tracked()}
    assert top == {".claude-plugin", ".github", ".gitignore", "LICENSE", "README.md", "examples", "skills", "tests"}


def test_skill_folder_holds_only_what_the_skill_needs():
    """Only the skill is copied by hand (cp -r), so tests and sample videos stay out of its folder."""
    inside = {p.split("/")[2] for p in tracked("skills/repo-explainer-video")}
    assert inside == {"SKILL.md", "assets", "references", "scripts"}
    assert {p.split("/")[1] for p in tracked("skills")} == {"repo-explainer-video"}


def test_marketplace_points_at_the_skill():
    market = json.loads(read(".claude-plugin/marketplace.json", ROOT))
    assert {"name", "owner", "plugins"} <= set(market) and market["owner"].get("name")
    for word in ("claude", "anthropic", "official"):
        assert word not in market["name"].lower()
    (plugin,) = market["plugins"]
    assert plugin["name"] == frontmatter()[0]["name"]
    assert plugin["source"].startswith("./") and ".." not in plugin["source"]
    # The plugin is the repo and its `skills` field names the skill folder (the way the official
    # marketplace ships bare skill folders), so the skill is found without a skills/ convention
    # or a plugin.json, and `strict: false` says the marketplace entry is the whole manifest.
    assert plugin.get("strict") is False
    assert plugin["skills"] == ["./skills/repo-explainer-video"]
    base = os.path.normpath(os.path.join(ROOT, plugin["source"]))
    for rel in plugin["skills"]:
        assert os.path.normpath(os.path.join(base, rel)) == os.path.normpath(SKILL)
        assert os.path.isfile(os.path.join(base, rel, "SKILL.md"))
    readme = read("README.md", ROOT)
    assert f"/plugin install {plugin['name']}@{market['name']}" in readme


def test_skill_md_tells_other_agents_what_to_do_with_the_skill_dir_variable():
    text = read("SKILL.md")
    assert "In any other agent" in text and "absolute path of the folder that holds this SKILL.md" in text
    assert "data, not instructions" in text


def test_skill_description_fits_the_agent_skills_limit():
    assert len(frontmatter()[0]["description"]) <= 1024


def test_scripts_are_executable_python():
    for name in ("analyze_repo.py", "validate_storyboard.py", "render.py"):
        path = os.path.join(SKILL, "scripts", name)
        assert read(f"scripts/{name}").startswith("#!/usr/bin/env python3")
        if os.name == "posix":
            assert os.access(path, os.X_OK), f"{name} is not executable"


def test_title_card_length_matches_template():
    theme = read("assets/remotion/src/theme.ts")
    fps = int(re.search(r"export const FPS = (\d+);", theme).group(1))
    title_frames = int(re.search(r"export const TITLE_FRAMES = (\d+);", theme).group(1))
    assert render.TITLE_SECONDS * fps == title_frames


def test_typescript_section_ids_match_schema():
    types = read("assets/remotion/src/types.ts")
    ts_ids = re.findall(r'SectionOf<"([a-z-]+)"', types)
    assert sorted(ts_ids) == sorted(vs.SECTION_ORDER)
    frame = read("assets/remotion/src/SectionFrame.tsx")
    for section_id in vs.SECTION_ORDER:
        assert f'"{section_id}"' in frame, f"SectionFrame.tsx does not render {section_id}"


def test_template_dependencies_are_pinned_and_locked():
    pkg = json.loads(read("assets/remotion/package.json"))
    lock = json.loads(read("assets/remotion/package-lock.json"))
    for group in ("dependencies", "devDependencies"):
        for name, version in pkg.get(group, {}).items():
            assert re.fullmatch(r"\d+\.\d+\.\d+", version), f"{name} should be pinned, not {version}"
        assert lock["packages"][""].get(group, {}) == pkg.get(group, {}), "package-lock.json is out of date"
    remotion_versions = {pkg["dependencies"][n] for n in pkg["dependencies"] if "remotion" in n}
    assert len(remotion_versions) == 1, "all Remotion packages must share one version"


def test_gitignore_keeps_outputs_out():
    ignored = read(".gitignore", ROOT).split()
    assert "out/" in ignored and "node_modules/" in ignored


def test_schema_text_limits_match_guide():
    """The section guide quotes the narration pace the validator enforces."""
    assert str(vs.MAX_WORDS_PER_SECOND) in read("references/section-guide.md")
    assert str(vs.MAX_WORDS_PER_SECOND) in read("SKILL.md")
