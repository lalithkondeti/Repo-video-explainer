#!/usr/bin/env python3
"""Validate a repo-explainer-video storyboard.

Usage:
    python validate_storyboard.py storyboard.json [--repo PATH]

Checks the storyboard against references/storyboard.schema.json, then checks
what a schema cannot express: section order, the limits of the quick and deep
modes, diagram edges, total length, narration pace, caption length, theme
contrast and (with --repo) that every path shown exists in the repo and every
code excerpt is inside its file.
Exit code 0 = valid, 1 = invalid. Standard library only.
"""
import argparse
import json
import os
import re
import sys

import ui_theme

HERE = os.path.dirname(os.path.abspath(__file__))
SCHEMA_PATH = os.path.join(HERE, "..", "references", "storyboard.schema.json")
SECTION_ORDER = ["overview", "tech-stack", "architecture", "data-model", "key-concepts", "how-it-works",
                 "design-choices", "watch-outs", "structure", "highlights", "get-started", "changes", "recap"]
MAX_WORDS_PER_SECOND = 2.8
DURATION_TOLERANCE = 0.10
# Limits of each mode: target length, longest section, traced flows, steps per flow, sections.
MODES = {
    "quick": {"target": (30, 180), "section": 40, "flows": 1, "steps": 6, "sections": 10},
    "deep": {"target": (240, 600), "section": 120, "flows": 3, "steps": 8, "sections": 16},
}
CAPTION_WORDS = 24  # a caption shows one whole sentence, in at most two lines
CAPTION_CHARS = 150
CODE_LINES = 16  # most lines one code excerpt may show (10 or fewer read best)
# Lists whose items may show code: section id -> content key.
CODE_ITEMS = {"how-it-works": "steps", "design-choices": "choices", "watch-outs": "items"}
SPLIT = re.compile(r"(?<=[.!?;:])\s+")  # keep in sync with scripts/voiceover.py

TYPES = {"object": dict, "array": list, "string": str, "boolean": bool, "null": type(None)}


def check(schema, value, where, root, errors):
    """Minimal JSON Schema (2020-12 subset) validator: the keywords the schema uses."""
    if "$ref" in schema:
        node = root
        for part in schema["$ref"].lstrip("#/").split("/"):
            node = node[part]
        return check(node, value, where, root, errors)
    if "oneOf" in schema:
        return check_one_of(schema["oneOf"], value, where, root, errors)
    if "enum" in schema and value not in schema["enum"]:
        errors.append(f"{where}: must be one of {', '.join(json.dumps(v) for v in schema['enum'])}")
        return
    if "const" in schema and value != schema["const"]:
        errors.append(f"{where}: must be {json.dumps(schema['const'])}")
        return
    t = schema.get("type")
    if t == "integer":
        if isinstance(value, bool) or not isinstance(value, int):
            errors.append(f"{where}: must be a whole number")
            return
    elif t == "number":
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            errors.append(f"{where}: must be a number")
            return
    elif t and not isinstance(value, TYPES[t]):
        errors.append(f"{where}: must be {'an' if t[0] in 'aeiou' else 'a'} {t}")
        return
    if isinstance(value, dict):
        props = schema.get("properties", {})
        for key in schema.get("required", []):
            if key not in value:
                errors.append(f"{where}: missing required field '{key}'")
        for key, val in value.items():
            if key in props:
                check(props[key], val, f"{where}.{key}", root, errors)
            elif schema.get("additionalProperties") is False:
                errors.append(f"{where}: unknown field '{key}' (allowed: {', '.join(props)})")
    if isinstance(value, list):
        if len(value) < schema.get("minItems", 0):
            errors.append(f"{where}: needs at least {schema['minItems']} items (has {len(value)})")
        if len(value) > schema.get("maxItems", float("inf")):
            errors.append(f"{where}: at most {schema['maxItems']} items allowed (has {len(value)})")
        if "items" in schema:
            for i, item in enumerate(value):
                check(schema["items"], item, f"{where}[{i}]", root, errors)
    if isinstance(value, str):
        if len(value.strip()) < schema.get("minLength", 0):
            errors.append(f"{where}: must not be empty")
        if len(value) > schema.get("maxLength", float("inf")):
            errors.append(f"{where}: {len(value)} characters, max {schema['maxLength']} (shorten: {value[:40]!r}...)")
        if "pattern" in schema and not re.search(schema["pattern"], value):
            errors.append(f"{where}: {value!r} does not match pattern {schema['pattern']}")
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        if value < schema.get("minimum", float("-inf")):
            errors.append(f"{where}: {value} is below the minimum {schema['minimum']}")
        if value > schema.get("maximum", float("inf")):
            errors.append(f"{where}: {value} is above the maximum {schema['maximum']}")


def check_one_of(options, value, where, root, errors):
    # Sections are told apart by their "id" const; report errors for the matching one.
    if isinstance(value, dict):
        for opt in options:
            target = opt
            while "$ref" in target:
                target = root["$defs"][target["$ref"].split("/")[-1]]
            if target.get("properties", {}).get("id", {}).get("const") == value.get("id"):
                return check(target, value, where, root, errors)
        ids = [root["$defs"][o["$ref"].split("/")[-1]]["properties"]["id"]["const"] for o in options]
        errors.append(f"{where}.id: {value.get('id')!r} is not a section id (use one of: {', '.join(ids)})")
        return
    matches = 0
    for opt in options:
        sub = []
        check(opt, value, where, root, sub)
        matches += not sub
    if matches != 1:
        errors.append(f"{where}: must match exactly one allowed shape")


def semantic_checks(sb, repo, errors):
    sections = sb["sections"]
    settings = sb["settings"]
    mode = settings.get("mode", "quick")
    limits = MODES[mode]
    ids = [s["id"] for s in sections]
    flows = ids.count("how-it-works")
    if len(set(ids)) + max(0, flows - 1) != len(ids):
        errors.append("sections: each section id may appear only once (how-it-works may repeat in a deep video)")
    if flows > limits["flows"]:
        errors.append(f"sections: a {mode} video traces at most {limits['flows']} flow(s) (has {flows} how-it-works sections)")
    order = [SECTION_ORDER.index(i) for i in ids if i in SECTION_ORDER]
    if order != sorted(order):
        errors.append(f"sections: must follow this order: {', '.join(i for i in SECTION_ORDER if i in ids)}")
    if len(sections) > limits["sections"]:
        errors.append(f"sections: a {mode} video has at most {limits['sections']} sections (has {len(sections)})")

    total = sum(s["durationSeconds"] for s in sections)
    target = settings["targetSeconds"]
    lo, hi = limits["target"]
    if not lo <= target <= hi:
        errors.append(f"settings.targetSeconds: a {mode} video is {lo}-{hi}s long (got {target:g}s)"
                      + ("; set settings.mode to \"deep\" for a longer video" if mode == "quick" and target > hi else ""))
    if abs(total - target) > target * DURATION_TOLERANCE:
        errors.append(f"sections: durations add up to {total:g}s but targetSeconds is {target:g}s "
                      f"(must be within {int(DURATION_TOLERANCE * 100)}%)")

    for i, s in enumerate(sections):
        where = f"sections[{i}] ({s['id']})"
        if s["durationSeconds"] > limits["section"]:
            errors.append(f"{where}: {s['durationSeconds']:g}s is longer than the {limits['section']}s a {mode} video allows per section")
        words = len(s["narration"].split())
        limit = int(s["durationSeconds"] * MAX_WORDS_PER_SECOND)
        if words > limit:
            errors.append(f"{where}: narration has {words} words; "
                          f"{s['durationSeconds']:g}s allows at most {limit}")
        if settings.get("captions", True):
            for sentence in SPLIT.split(s["narration"].strip()):
                if len(sentence.split()) > CAPTION_WORDS or len(sentence) > CAPTION_CHARS:
                    errors.append(f"{where}: sentence too long for a caption ({len(sentence.split())} words, "
                                  f"{len(sentence)} characters; max {CAPTION_WORDS} words, {CAPTION_CHARS} characters): "
                                  f"{sentence[:60]!r}... Split it.")
        c = s["content"]
        if s["id"] in ("architecture", "data-model"):
            key, rel, one = ("nodes", "edges", "node") if s["id"] == "architecture" else ("entities", "relations", "entity")
            node_ids = [n["id"] for n in c[key]]
            if len(set(node_ids)) != len(node_ids):
                errors.append(f"sections[{i}].content.{key}: {one} ids must be unique")
            seen = set()
            for j, e in enumerate(c[rel]):
                for end in ("from", "to"):
                    if e[end] not in node_ids:
                        errors.append(f"sections[{i}].content.{rel}[{j}].{end}: {e[end]!r} is not a{'n' if one == 'entity' else ''} {one} id")
                if e["from"] == e["to"]:
                    errors.append(f"sections[{i}].content.{rel}[{j}]: cannot point to itself")
                if (e["from"], e["to"]) in seen:
                    errors.append(f"sections[{i}].content.{rel}[{j}]: duplicate {rel[:-1]}")
                seen.add((e["from"], e["to"]))
        if s["id"] == "how-it-works" and len(c["steps"]) > limits["steps"]:
            errors.append(f"sections[{i}].content.steps: a {mode} video shows at most {limits['steps']} steps per flow")
        key = CODE_ITEMS.get(s["id"])
        for j, item in enumerate(c.get(key, []) if key else []):
            if item.get("code"):
                check_code(item["code"], f"sections[{i}].content.{key}[{j}].code", repo, errors)
        if s["id"] == "get-started" and not any(c.get(k) for k in ("install", "run", "test")):
            errors.append(f"sections[{i}].content: give at least one install, run or test command")

    theme = settings.get("theme")
    for problem in ui_theme.problems(theme) if theme else []:
        errors.append(f"settings.theme: {problem}")

    if repo:
        for where, path in shown_paths(sections):
            if not os.path.exists(os.path.join(repo, path.rstrip("/"))):
                errors.append(f"{where}: {path!r} does not exist in {repo} (use a real path from the analysis)")


def check_code(code, where, repo, errors):
    """The line range must be sensible, and (with repo) inside a text file that exists."""
    first, last = code["from"], code["to"]
    if last < first:
        errors.append(f"{where}: 'to' ({last}) is before 'from' ({first})")
        return
    if last - first + 1 > CODE_LINES:
        errors.append(f"{where}: {last - first + 1} lines; show at most {CODE_LINES} (pick the lines that matter)")
    focus = code.get("focus")
    if focus and not (first <= focus[0] <= focus[1] <= last):
        errors.append(f"{where}.focus: {focus} must be inside {first}-{last}, first line first")
    if not repo:
        return
    lines = read_lines(os.path.join(repo, code["path"]))
    if lines is None:
        return  # the path check reports a missing file
    if lines is False:
        errors.append(f"{where}: {code['path']!r} is not a text file")
    elif last > len(lines):
        errors.append(f"{where}: {code['path']!r} has {len(lines)} lines; {first}-{last} is past the end")
    elif not any(line.strip() for line in lines[first - 1:last]):
        errors.append(f"{where}: lines {first}-{last} of {code['path']!r} are blank")


def read_lines(path):
    """Lines of a UTF-8 text file; None if it doesn't exist, False if it isn't text."""
    if not os.path.isfile(path):
        return None
    if os.path.islink(path):  # never read through a link: it could point outside the repo
        return False
    try:
        with open(path, encoding="utf-8") as f:
            text = f.read()
    except (UnicodeDecodeError, OSError):
        return False
    return False if "\0" in text else text.splitlines()


def shown_paths(sections):
    keys = {"architecture": [("nodes", "path")], "data-model": [("entities", "path")],
            "how-it-works": [("steps", "path")], "design-choices": [("choices", "path")], "watch-outs": [("items", "path")],
            "structure": [("entries", "path")], "changes": [("items", "path")]}
    for i, s in enumerate(sections):
        c = s["content"]
        for key, field in keys.get(s["id"], []):
            for j, item in enumerate(c.get(key, [])):
                if item.get(field):
                    yield f"sections[{i}].content.{key}[{j}].{field}", item[field]
                if item.get("code"):
                    yield f"sections[{i}].content.{key}[{j}].code.path", item["code"]["path"]


def validate(storyboard, repo=None):
    """Return a list of error strings (empty when valid)."""
    with open(SCHEMA_PATH, encoding="utf-8") as f:
        schema = json.load(f)
    errors = []
    check(schema, storyboard, "storyboard", schema, errors)
    if not errors:
        semantic_checks(storyboard, repo, errors)
    return errors


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("storyboard")
    ap.add_argument("--repo", help="repo root; checks that every path shown exists")
    args = ap.parse_args()
    try:
        with open(args.storyboard, encoding="utf-8") as f:
            sb = json.load(f)
    except (OSError, ValueError) as e:
        print(f"INVALID: cannot read {args.storyboard}: {e}")
        return 1
    if args.repo and not os.path.isdir(args.repo):
        print(f"INVALID: --repo {args.repo} is not a directory")
        return 1
    errors = validate(sb, args.repo)
    if errors:
        print(f"INVALID: {len(errors)} problem(s)")
        for e in errors:
            print(f"  - {e}")
        return 1
    total = sum(s["durationSeconds"] for s in sb["sections"])
    print(f"OK: {sb['settings'].get('mode', 'quick')} video, {len(sb['sections'])} sections ({', '.join(s['id'] for s in sb['sections'])}), {total:g}s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
