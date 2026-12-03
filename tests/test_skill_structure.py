"""Checks that the skill is laid out the way Claude Code expects, and that the
pieces that must agree with each other (Python, schema, TypeScript) do."""
import json
import os
import re

import pytest
from conftest import ROOT

import render
import validate_storyboard as vs


def read(rel):
    with open(os.path.join(ROOT, rel), encoding="utf-8") as f:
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


@pytest.mark.parametrize("doc", ["SKILL.md", "README.md"])
def test_paths_mentioned_in_docs_exist(doc):
    text = read(doc)
    paths = set(re.findall(r"`((?:scripts|references|assets|examples)/[\w./-]+)`", text))
    paths |= set(re.findall(r"\]\(((?:scripts|references|assets|examples)/[\w./-]*)\)", text))
    assert paths, "expected the doc to point at skill files"
    for p in paths:
        assert os.path.exists(os.path.join(ROOT, p)), f"{doc} mentions {p}, which does not exist"


def test_scripts_are_executable_python():
    for name in ("analyze_repo.py", "validate_storyboard.py", "render.py"):
        path = os.path.join(ROOT, "scripts", name)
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
    ignored = read(".gitignore").split()
    assert "out/" in ignored and "node_modules/" in ignored


def test_schema_text_limits_match_guide():
    """The section guide quotes the narration pace the validator enforces."""
    assert str(vs.MAX_WORDS_PER_SECOND) in read("references/section-guide.md")
    assert str(vs.MAX_WORDS_PER_SECOND) in read("SKILL.md")
