"""Tests for scripts/analyze_repo.py on small, hand-made repositories."""
import json
import os
import subprocess
import sys

import pytest
from conftest import SCRIPTS, SKILL

import analyze_repo


def edges(analysis):
    return {(e["from"], e["to"]) for e in analysis["dependencyGraph"]["edges"]}


PYTHON_REPO = {
    "README.md": "# Demo\n\nDemo stores notes.\n\n```bash\npip install -e .\npytest\n```\n",
    "pyproject.toml": '[project]\nname = "demo"\ndescription = "Stores notes"\n'
                      'dependencies = ["fastapi>=0.100", "sqlalchemy"]\n'
                      '[project.scripts]\ndemo = "demo.cli:main"\n',
    "demo/__init__.py": "",
    "demo/cli.py": "from demo.api import serve\n\ndef main():\n    serve()\n",
    "demo/api.py": "from fastapi import FastAPI\nfrom . import store\n\ndef serve():\n    store.save()\n",
    "demo/store.py": "import sqlalchemy\n\ndef save():\n    pass\n",
    "tests/test_store.py": "from demo import store\n",
}


def test_python_repo(make_repo):
    a = analyze_repo.analyze(make_repo(PYTHON_REPO))
    assert a["stats"]["codeFiles"] == 5
    assert a["languages"][0]["name"] == "Python"
    assert a["readme"]["path"] == "README.md"
    assert a["tests"]["files"] == 1
    cmds = {k: [c["cmd"] for c in v] for k, v in a["commands"].items()}
    assert "pip install -e ." in cmds["install"]
    assert "pytest" in cmds["test"]
    if sys.version_info >= (3, 11):  # TOML manifests are parsed on 3.11+
        assert "FastAPI" in a["frameworks"]
        deps = a["manifests"][0]["dependencies"]
        assert "fastapi" in deps and "sqlalchemy" in deps
    # Absolute and relative imports both resolve to files in the repo.
    e = edges(a)
    assert ("demo/cli.py", "demo/api.py") in e
    assert ("demo/api.py", "demo/store.py") in e
    assert a["warnings"] == [] or all("TOML" in w for w in a["warnings"])


TS_REPO = {
    "package.json": json.dumps({
        "name": "web", "description": "A web app", "main": "src/index.ts",
        "scripts": {"dev": "vite", "test": "vitest"},
        "dependencies": {"react": "^19", "express": "^5"},
        "devDependencies": {"vitest": "^3"},
    }),
    "tsconfig.json": '{\n  // comments are allowed\n  "compilerOptions": {"baseUrl": ".", "paths": {"@/*": ["src/*"]}}\n}\n',
    "src/index.ts": 'import { start } from "./server";\nimport { fmt } from "@/lib/format";\nstart(fmt);\n',
    "src/server.ts": 'import express from "express";\nexport const start = (f: unknown) => express();\n',
    "src/lib/format.ts": "export const fmt = (s: string) => s.trim();\n",
}


def test_typescript_repo_with_path_alias(make_repo):
    a = analyze_repo.analyze(make_repo(TS_REPO))
    assert a["languages"][0]["name"] == "TypeScript"
    assert {"React", "Express"} <= set(a["frameworks"])
    assert any(ep["path"] == "src/index.ts" for ep in a["entryPoints"])
    e = edges(a)
    assert ("src/index.ts", "src/server.ts") in e
    # "@/lib/format" resolves through tsconfig "@/*"; src/lib is grouped as one module.
    assert ("src/index.ts", "src/lib") in e or ("src/index.ts", "src/lib/format.ts") in e
    cmds = {k: [c["cmd"] for c in v] for k, v in a["commands"].items()}
    assert "npm run dev" in cmds["run"]
    assert "npm test" in cmds["test"] or "npm run test" in cmds["test"]


GO_REPO = {
    "go.mod": "module example.com/shop\n\ngo 1.22\n\nrequire github.com/go-chi/chi/v5 v5.0.0\n",
    "main.go": 'package main\n\nimport (\n\t"example.com/shop/handlers"\n)\n\nfunc main() { handlers.Run() }\n',
    "handlers/handlers.go": 'package handlers\n\nimport "example.com/shop/store"\n\nfunc Run() { store.Get() }\n',
    "store/store.go": "package store\n\nfunc Get() {}\n",
}


def test_go_repo(make_repo):
    a = analyze_repo.analyze(make_repo(GO_REPO))
    assert a["languages"][0]["name"] == "Go"
    assert a["manifests"][0]["type"] == "go"
    assert "github.com/go-chi/chi/v5" in a["manifests"][0]["dependencies"]
    e = edges(a)
    assert any(f.startswith("main") or f == "." for f, _ in e), e
    assert any(t.startswith("handlers") for _, t in e), e
    assert any(t.startswith("store") for _, t in e), e
    assert any(ep["path"] == "main.go" for ep in a["entryPoints"])


def test_repo_without_code_or_readme(make_repo):
    a = analyze_repo.analyze(make_repo({"notes.txt": "just text\n"}))
    assert a["stats"]["codeFiles"] == 0
    assert a["readme"] is None
    assert any("README" in w for w in a["warnings"])
    assert any("code" in w.lower() for w in a["warnings"])


def test_skips_dependency_and_build_folders(make_repo):
    files = dict(PYTHON_REPO)
    files["node_modules/left-pad/index.js"] = "module.exports = 1;\n"
    files[".venv/lib/site.py"] = "import os\n"
    a = analyze_repo.analyze(make_repo(files))
    paths = [m["path"] for m in a["modules"]]
    assert not any("node_modules" in p or ".venv" in p for p in paths)
    assert a["stats"]["codeFiles"] == 5


def test_all_output_paths_exist(make_repo):
    """Every path the analysis reports must be a real, repo-relative, '/'-separated path."""
    import os
    root = make_repo(TS_REPO)
    a = analyze_repo.analyze(root)
    paths = [m["path"] for m in a["modules"]] + [e["path"] for e in a["entryPoints"] if e.get("path")]
    paths += [t["path"] for t in a["tree"]]
    for p in paths:
        assert not p.startswith("/") and "\\" not in p
        assert os.path.exists(os.path.join(root, p.rstrip("/"))), p


def test_cli_writes_json(make_repo, tmp_path):
    root = make_repo(PYTHON_REPO)
    out = tmp_path / "out" / "analysis.json"
    subprocess.run([sys.executable, f"{SCRIPTS}/analyze_repo.py", root, "-o", str(out)], check=True)
    data = json.loads(out.read_text(encoding="utf-8"))
    assert data["stats"]["codeFiles"] == 5


def test_cli_rejects_missing_dir(tmp_path):
    r = subprocess.run([sys.executable, f"{SCRIPTS}/analyze_repo.py", str(tmp_path / "nope")],
                       capture_output=True, text=True)
    assert r.returncode == 2
    assert "not a directory" in r.stderr


def test_analyzes_this_skill_repo():
    """The skill itself: Python scripts plus a TypeScript Remotion template."""
    a = analyze_repo.analyze(SKILL)
    names = {lang["name"] for lang in a["languages"]}
    assert {"Python", "TypeScript"} <= names
    assert ("scripts/render.py", "scripts/validate_storyboard.py") in edges(a)
    assert "Remotion" in a["frameworks"]


@pytest.mark.parametrize("text,expected", [
    ("import os, sys\n", ["os", "sys"]),
    ("from .store import save\n", [".store:save"]),
    ("from . import store, api as web\n", [".:store", ".:api"]),
    ("from pkg.mod import (\n    a,\n    b,\n)\n", ["pkg.mod:a", "pkg.mod:b"]),
    ("from x import *\n", ["x"]),
])
def test_python_import_extraction(text, expected):
    assert analyze_repo.extract_imports("Python", text) == expected


def test_python_from_import_of_submodules(make_repo):
    """`from . import views` and `from app import models` point at the submodules."""
    a = analyze_repo.analyze(make_repo({
        "app/__init__.py": "",
        "app/urls.py": "from . import views\n",
        "app/views.py": "from app import models\nfrom .models import Item\n",
        "app/models.py": "class Item: pass\n",
        "app/big.py": "x = 1\n" * 500,
    }))
    e = edges(a)
    assert ("app/urls.py", "app/views.py") in e
    assert ("app/views.py", "app/models.py") in e


def test_readme_folder_tree_is_not_a_command(make_repo):
    readme = ("# Shop\n\nA shop.\n\n```bash\nnpm run dev   # starts on port 3000\n```\n\n"
              "```\nshop/\n├── docker-compose.yml   # postgres + backend\n│   └── tests/   # pytest suite\n"
              "└── .github/workflows/ci.yml   # build on every push\n```\n")
    a = analyze_repo.analyze(make_repo({"README.md": readme, "app.py": "print(1)\n"}))
    cmds = [c["cmd"] for group in a["commands"].values() for c in group]
    assert "npm run dev" in cmds
    assert not any(c[0] in "├│└" or "#" in c for c in cmds), cmds


@pytest.mark.parametrize("raw,expected", [
    ("git@github.com:acme/shop.git", "https://github.com/acme/shop"),
    ("ssh://git@gitlab.com/group/sub/app.git", "https://gitlab.com/group/sub/app"),
    ("https://user:token@github.com/acme/shop.git?ref=1#x", "https://github.com/acme/shop"),
    ("https://github.com/acme/shop/", "https://github.com/acme/shop"),
    ("https://GitHub.com:443/acme/shop", "https://github.com/acme/shop"),
    ("http://proxy@127.0.0.1:8080/git/acme/shop", None),
    ("https://localhost/acme/shop", None),
    ("http://gitserver/acme/shop", None),
    ("https://github.com/", None),
    ("/srv/git/shop.git", None),
    ("", None),
])
def test_public_url_keeps_only_a_safe_web_address(raw, expected):
    assert analyze_repo.public_url(raw) == expected


def test_repo_url_comes_from_the_origin_remote(make_repo):
    root = make_repo({"app.py": "print(1)\n"})
    assert analyze_repo.analyze(root)["repo"]["url"] is None  # not a git repo
    subprocess.run(["git", "init", "-q", root], check=True)
    assert analyze_repo.analyze(root)["repo"]["url"] is None  # no remote
    subprocess.run(["git", "-C", root, "remote", "add", "origin", "git@github.com:acme/shop.git"], check=True)
    assert analyze_repo.analyze(root)["repo"]["url"] == "https://github.com/acme/shop"


def link_or_skip(target, link):
    try:
        os.symlink(target, link)
    except (OSError, NotImplementedError, AttributeError):
        pytest.skip("this system can't create symbolic links")


def test_symlinks_are_never_followed(make_repo, tmp_path):
    """A README that links to a file outside the repo must not leak that file's text."""
    secret = tmp_path / "secret.txt"
    secret.write_text("TOP-SECRET-TOKEN\n", encoding="utf-8")
    repo = make_repo({"main.py": "print('hi')\n"})
    link_or_skip(str(secret), os.path.join(repo, "README.md"))
    assert analyze_repo.read_text(repo, "README.md") == ""
    files, _, _ = analyze_repo.list_files(repo)
    assert "README.md" not in files and "main.py" in files
    assert "TOP-SECRET-TOKEN" not in json.dumps(analyze_repo.analyze(repo))
