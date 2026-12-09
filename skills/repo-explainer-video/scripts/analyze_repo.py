#!/usr/bin/env python3
"""Survey a code repository and print structured JSON for repo-explainer-video.

Usage:
    python analyze_repo.py <repo_path> [-o analysis.json]

Standard library only (Python 3.8+; TOML manifests are parsed only on 3.11+).
The output describes languages, manifests, frameworks, infrastructure, entry
points, a module dependency graph, a folder tree, the README and run/test
commands, and the colours of the project's own UI (see ui_theme.py). Every path in the output is relative to the repo root, with "/".
"""
import argparse
import json
import os
import re
import stat
import subprocess
import sys
from collections import Counter, defaultdict

import ui_theme

try:
    import tomllib
except ImportError:  # Python < 3.11
    tomllib = None

MAX_LIST_FILES = 200_000   # stop listing files after this many
MAX_SCAN_FILES = 3_000     # read at most this many code files for imports
MAX_READ_BYTES = 512_000   # read at most this much of any one file
MAX_MODULES = 25

SKIP_DIRS = {
    ".git", ".hg", ".svn", "node_modules", "vendor", "bower_components", "dist", "build",
    "target", ".venv", "venv", "__pycache__", ".next", ".nuxt", ".svelte-kit", ".turbo",
    ".tox", ".nox", ".mypy_cache", ".pytest_cache", ".ruff_cache", "coverage", ".idea",
    ".vscode", ".gradle", ".cache", "site-packages", "Pods", "DerivedData", ".terraform",
}

LANGUAGES = {
    ".py": "Python", ".pyi": "Python", ".js": "JavaScript", ".mjs": "JavaScript",
    ".cjs": "JavaScript", ".jsx": "JavaScript", ".ts": "TypeScript", ".tsx": "TypeScript",
    ".mts": "TypeScript", ".cts": "TypeScript", ".go": "Go", ".rs": "Rust", ".java": "Java",
    ".kt": "Kotlin", ".kts": "Kotlin", ".scala": "Scala", ".groovy": "Groovy", ".rb": "Ruby",
    ".php": "PHP", ".cs": "C#", ".fs": "F#", ".c": "C", ".h": "C", ".cc": "C++", ".cpp": "C++",
    ".cxx": "C++", ".hpp": "C++", ".hh": "C++", ".m": "Objective-C", ".mm": "Objective-C++",
    ".swift": "Swift", ".dart": "Dart", ".ex": "Elixir", ".exs": "Elixir", ".erl": "Erlang",
    ".hs": "Haskell", ".ml": "OCaml", ".clj": "Clojure", ".lua": "Lua", ".r": "R",
    ".jl": "Julia", ".pl": "Perl", ".zig": "Zig", ".nim": "Nim", ".sol": "Solidity",
    ".sh": "Shell", ".bash": "Shell", ".zsh": "Shell", ".ps1": "PowerShell", ".sql": "SQL",
    ".html": "HTML", ".css": "CSS", ".scss": "SCSS", ".sass": "Sass", ".less": "Less",
    ".vue": "Vue", ".svelte": "Svelte", ".astro": "Astro", ".tf": "HCL",
    ".proto": "Protocol Buffers",
}

MANIFEST_TYPES = {
    "package.json": "npm", "pyproject.toml": "python", "setup.py": "python",
    "setup.cfg": "python", "requirements.txt": "python", "Pipfile": "python",
    "go.mod": "go", "Cargo.toml": "cargo", "pom.xml": "maven", "build.gradle": "gradle",
    "build.gradle.kts": "gradle", "Gemfile": "ruby", "composer.json": "composer",
    "mix.exs": "elixir", "pubspec.yaml": "dart", "Package.swift": "swift",
    "CMakeLists.txt": "cmake", "deno.json": "deno",
}

# dependency name (lowercase, exact or "name/..." prefix) -> framework label
FRAMEWORKS = {
    "react": "React", "next": "Next.js", "vue": "Vue", "nuxt": "Nuxt", "svelte": "Svelte",
    "@sveltejs/kit": "SvelteKit", "@angular/core": "Angular", "solid-js": "Solid",
    "express": "Express", "fastify": "Fastify", "koa": "Koa", "@nestjs/core": "NestJS",
    "hono": "Hono", "electron": "Electron", "react-native": "React Native", "vite": "Vite",
    "webpack": "webpack", "tailwindcss": "Tailwind CSS", "@chakra-ui/react": "Chakra UI",
    "@tanstack/react-query": "TanStack Query", "@tanstack/react-router": "TanStack Router",
    "@reduxjs/toolkit": "Redux", "redux": "Redux", "graphql": "GraphQL",
    "@apollo/client": "Apollo Client", "@prisma/client": "Prisma", "prisma": "Prisma",
    "typeorm": "TypeORM", "sequelize": "Sequelize", "mongoose": "Mongoose", "jest": "Jest",
    "vitest": "Vitest", "@playwright/test": "Playwright", "cypress": "Cypress",
    "remotion": "Remotion", "three": "three.js", "d3": "D3", "socket.io": "Socket.IO",
    "astro": "Astro", "django": "Django", "flask": "Flask", "fastapi": "FastAPI",
    "starlette": "Starlette", "sqlalchemy": "SQLAlchemy", "sqlmodel": "SQLModel",
    "pydantic": "Pydantic", "celery": "Celery", "torch": "PyTorch",
    "tensorflow": "TensorFlow", "jax": "JAX", "numpy": "NumPy", "pandas": "pandas",
    "scikit-learn": "scikit-learn", "transformers": "Hugging Face Transformers",
    "langchain": "LangChain", "alembic": "Alembic", "pytest": "pytest", "click": "Click",
    "typer": "Typer", "requests": "Requests", "httpx": "HTTPX", "aiohttp": "aiohttp",
    "scrapy": "Scrapy", "streamlit": "Streamlit", "gradio": "Gradio",
    "github.com/gin-gonic/gin": "Gin", "github.com/labstack/echo": "Echo",
    "github.com/gofiber/fiber": "Fiber", "github.com/spf13/cobra": "Cobra",
    "gorm.io/gorm": "GORM", "google.golang.org/grpc": "gRPC", "github.com/go-chi/chi": "chi",
    "tokio": "Tokio", "actix-web": "Actix Web", "axum": "Axum", "rocket": "Rocket",
    "serde": "Serde", "clap": "clap", "diesel": "Diesel", "sqlx": "SQLx", "tauri": "Tauri",
    "bevy": "Bevy", "rails": "Ruby on Rails", "sinatra": "Sinatra", "rspec": "RSpec",
    "laravel/framework": "Laravel",
}
# substring of a Maven/Gradle/NuGet coordinate -> framework label
FRAMEWORK_SUBSTRINGS = {
    "spring-boot": "Spring Boot", "hibernate": "Hibernate", "junit": "JUnit",
    "microsoft.aspnetcore": "ASP.NET Core", "entityframeworkcore": "Entity Framework Core",
    "symfony/": "Symfony",
}

INFRA_FILES = {
    "Dockerfile": "Docker", "docker-compose.yml": "Docker Compose",
    "docker-compose.yaml": "Docker Compose", "compose.yml": "Docker Compose",
    "compose.yaml": "Docker Compose", ".gitlab-ci.yml": "GitLab CI", "Jenkinsfile": "Jenkins",
    ".travis.yml": "Travis CI", "Chart.yaml": "Helm", "serverless.yml": "Serverless Framework",
    "vercel.json": "Vercel", "netlify.toml": "Netlify", "Procfile": "Procfile (Heroku-style)",
    "fly.toml": "Fly.io", "app.yaml": "Google App Engine", "Makefile": "Make",
    "skaffold.yaml": "Skaffold", "kustomization.yaml": "Kustomize",
}
INFRA_PREFIXES = {
    ".github/workflows/": "GitHub Actions", ".circleci/": "CircleCI",
    ".devcontainer/": "Dev Containers",
}

ENTRY_NAMES = {
    "main.py", "__main__.py", "app.py", "manage.py", "wsgi.py", "asgi.py", "cli.py",
    "server.js", "server.ts", "index.js", "index.ts", "main.js", "main.ts", "main.tsx",
    "main.jsx", "app.js", "app.ts", "main.go", "main.rs", "lib.rs", "Program.cs",
    "Main.java", "main.c", "main.cpp", "index.php", "main.dart", "main.swift",
}
TEST_DIR_NAMES = {"test", "tests", "__tests__", "spec", "specs", "testing", "e2e"}
# directories whose manifests and main files are not the product itself
AUX_DIRS = TEST_DIR_NAMES | {"examples", "example", "_examples", "samples", "sample", "benchmarks",
                             "benchmark", "bench", "fixtures", "docs", "runtime-tests", "perf-measures"}


def is_aux(path):
    return any(p in AUX_DIRS for p in path.split("/")[:-1])
TEST_FILE_RE = re.compile(
    r"(^test_.*\.py$|.*_test\.py$|.*_test\.go$|.*\.(test|spec)\.[cm]?[jt]sx?$|.*Tests?\.(java|kt|cs)$|.*_spec\.rb$)")
JS_EXTS = [".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs", ".mts", ".cts", ".vue", ".svelte"]

# Groups: 1 = "from" module, 2 = names after "import (" ... ")", 3 = names after a plain
# "from ... import", 4 = modules of an "import a, b" statement.
PY_IMPORT = re.compile(r"^[ \t]*(?:from[ \t]+(\.*[\w.]*)[ \t]+import[ \t]*(?:\(([\w\s,]*)\)|([\w \t,]*))"
                       r"|import[ \t]+([\w.]+(?:[ \t]*,[ \t]*[\w.]+)*))", re.M)
JS_IMPORT = re.compile(r"""(?:import|export)\s[^'";]*?\sfrom\s*['"]([^'"]+)['"]|\bimport\s*\(?\s*['"]([^'"]+)['"]|\brequire\s*\(\s*['"]([^'"]+)['"]""")
GO_IMPORT_BLOCK = re.compile(r"^import\s*\(([^)]*)\)", re.M)
GO_IMPORT_ONE = re.compile(r'^import\s+(?:[\w.]+\s+)?"([^"]+)"', re.M)
RUST_USE = re.compile(r"^\s*(?:pub(?:\([^)]*\))?\s+)?use\s+([\w:]+)", re.M)
JVM_IMPORT = re.compile(r"^\s*import\s+(?:static\s+)?([\w.]+)", re.M)
CS_USING = re.compile(r"^\s*using\s+(?:static\s+)?([\w.]+)\s*;", re.M)
C_INCLUDE = re.compile(r'^\s*#\s*include\s*"([^"]+)"', re.M)
RUBY_REQ = re.compile(r"""^\s*(require_relative|require)\s*\(?\s*['"]([^'"]+)['"]""", re.M)
PHP_USE = re.compile(r"^\s*use\s+([\w\\]+)", re.M)


def posix(path):
    return path.replace(os.sep, "/")


def read_text(root, rel, limit=MAX_READ_BYTES):
    path = os.path.join(root, rel)
    if os.path.islink(path):  # a link could point outside the repo (e.g. README.md -> ~/.ssh/id_rsa)
        return ""
    try:
        with open(path, "rb") as f:
            data = f.read(limit)
    except OSError:
        return ""
    if b"\0" in data[:4096]:
        return ""
    return data.decode("utf-8", "replace")


def skipped(rel):
    return any(part in SKIP_DIRS for part in rel.split("/")[:-1])


def remote_url(root):
    """The public web address of the repo's `origin` remote, or None. Credentials,
    ports, queries and `.git` are dropped, and local or private hosts give None, so only
    an address that is safe to show on screen comes back."""
    if not os.path.exists(os.path.join(root, ".git")):
        return None
    try:
        raw = subprocess.run(["git", "-C", root, "remote", "get-url", "origin"],
                             capture_output=True, check=True, timeout=20).stdout.decode("utf-8", "replace").strip()
    except (OSError, subprocess.SubprocessError):
        return None
    return public_url(raw)


def public_url(raw):
    """Normalise a git remote (https or scp-style ssh) to https://host/path, or None."""
    m = re.match(r"^(?:ssh://)?[^@/\s]+@([^:/\s]+)[:/](.+)$", raw)  # git@host:owner/repo
    if m and not raw.startswith(("http://", "https://")):
        host, path = m.group(1), m.group(2)
    else:
        m = re.match(r"^https?://(?:[^@/\s]*@)?([^/:?#\s]+)(?::\d+)?/([^?#\s]+)", raw)
        if not m:
            return None
        host, path = m.group(1), m.group(2)
    host = host.lower()
    if host in ("localhost",) or "." not in host or re.match(r"^[\d.]+$", host) or ":" in host:
        return None
    path = re.sub(r"\.git/?$", "", path.strip("/"))
    if not re.match(r"^[\w.-]+(/[\w.-]+)+$", path):
        return None
    return f"https://{host}/{path}"


def list_files(root):
    """Return ({relative path: size in bytes}, truncated flag, used_git flag).
    Uses `git ls-files` (respects .gitignore) when possible, else walks the tree."""
    sizes = {}
    names = None
    if os.path.exists(os.path.join(root, ".git")):
        try:
            out = subprocess.run(
                ["git", "-C", root, "ls-files", "-z", "-co", "--exclude-standard"],
                capture_output=True, check=True, timeout=120).stdout
            names = [f for f in out.decode("utf-8", "replace").split("\0") if f]
        except (OSError, subprocess.SubprocessError):
            names = None
    if names is not None:
        for f in names:
            if skipped(f):
                continue
            try:
                st = os.lstat(os.path.join(root, f))  # lstat: a symlink is skipped, never followed
            except OSError:  # deleted but still tracked
                continue
            if stat.S_ISREG(st.st_mode):
                sizes[f] = st.st_size
            if len(sizes) > MAX_LIST_FILES:
                break
    else:
        stack = [""]
        while stack and len(sizes) <= MAX_LIST_FILES:
            rel = stack.pop()
            try:
                entries = os.scandir(os.path.join(root, rel))
            except OSError:
                continue
            with entries:
                for e in entries:
                    path = f"{rel}/{e.name}" if rel else e.name
                    if e.is_dir(follow_symlinks=False):
                        if e.name not in SKIP_DIRS:
                            stack.append(path)
                    elif e.is_file(follow_symlinks=False):
                        sizes[path] = e.stat(follow_symlinks=False).st_size
    truncated = len(sizes) > MAX_LIST_FILES
    files = sorted(sizes)[:MAX_LIST_FILES]
    return {f: sizes[f] for f in files}, truncated, names is not None


def language_of(rel):
    ext = os.path.splitext(rel)[1].lower()
    if rel.endswith(".min.js") or rel.endswith(".d.ts"):
        return None
    return LANGUAGES.get(ext)


def dep_name(spec):
    m = re.match(r"\s*([A-Za-z0-9_.\-@/]+)", spec)
    return m.group(1) if m else None


def load_toml(root, rel, warnings):
    if tomllib is None:
        warnings.append(f"{rel}: not parsed (TOML needs Python 3.11+)")
        return {}
    try:
        return tomllib.loads(read_text(root, rel))
    except Exception as e:  # malformed manifest should not stop the survey
        warnings.append(f"{rel}: TOML parse error ({e.__class__.__name__})")
        return {}


def manifest_type(name):
    return MANIFEST_TYPES.get(name) or ("dotnet" if name.endswith(".csproj") else None)


def parse_manifest(root, rel, warnings):
    name = rel.split("/")[-1]
    info = {"path": rel, "type": manifest_type(name)}
    text = read_text(root, rel)
    deps, dev_deps = [], []
    if name in ("package.json", "composer.json", "deno.json"):
        try:
            data = json.loads(text)
        except ValueError:
            warnings.append(f"{rel}: invalid JSON")
            data = {}
        if not isinstance(data, dict):
            data = {}
        for key in ("name", "description", "version"):
            if isinstance(data.get(key), str):
                info[key] = data[key]
        deps = list((data.get("dependencies") or data.get("require") or {}).keys())
        dev_deps = list((data.get("devDependencies") or data.get("require-dev") or {}).keys())
        if name == "package.json":
            scripts = data.get("scripts")
            if isinstance(scripts, dict):
                info["scripts"] = {k: v for k, v in scripts.items() if isinstance(v, str)}
            for key in ("main", "bin", "workspaces"):
                if data.get(key):
                    info[key] = data[key]
    elif name == "pyproject.toml":
        data = load_toml(root, rel, warnings)
        project = data.get("project", {})
        poetry = data.get("tool", {}).get("poetry", {})
        for key in ("name", "description", "version"):
            val = project.get(key) or poetry.get(key)
            if isinstance(val, str):
                info[key] = val
        deps = [dep_name(d) for d in project.get("dependencies", []) if isinstance(d, str)]
        deps += [d for d in poetry.get("dependencies", {}) if d.lower() != "python"]
        for group in project.get("optional-dependencies", {}).values():
            dev_deps += [dep_name(d) for d in group if isinstance(d, str)]
        for group in data.get("dependency-groups", {}).values():
            dev_deps += [dep_name(d) for d in group if isinstance(d, str)]
        scripts = dict(project.get("scripts", {}))
        scripts.update(poetry.get("scripts", {}))
        if scripts:
            info["scripts"] = {k: v for k, v in scripts.items() if isinstance(v, str)}
        if "pytest" in data.get("tool", {}):
            info["pytestConfigured"] = True
    elif name == "setup.py":
        m = re.search(r"name\s*=\s*['\"]([^'\"]+)", text)
        if m:
            info["name"] = m.group(1)
        m = re.search(r"install_requires\s*=\s*\[([^\]]*)\]", text, re.S)
        if m:
            deps = [dep_name(d) for d in re.findall(r"['\"]([^'\"]+)['\"]", m.group(1))]
        scripts = re.findall(r"['\"]([\w.-]+)\s*=\s*([\w.]+:\w+)['\"]", text)
        if scripts:
            info["scripts"] = dict(scripts)
    elif name == "requirements.txt":
        for line in text.splitlines():
            line = line.split("#")[0].strip()
            if line and not line.startswith("-"):
                deps.append(dep_name(line))
    elif name == "go.mod":
        m = re.search(r"^module\s+(\S+)", text, re.M)
        if m:
            info["name"] = m.group(1)
        for block in re.findall(r"^require\s*\(([^)]*)\)", text, re.M):
            deps += [ln.split()[0] for ln in block.splitlines() if ln.strip() and not ln.strip().startswith("//")]
        deps += re.findall(r"^require[ \t]+([^\s(]\S*)[ \t]+\S+", text, re.M)
    elif name == "Cargo.toml":
        data = load_toml(root, rel, warnings)
        package = data.get("package", {})
        for key in ("name", "description", "version"):
            if isinstance(package.get(key), str):
                info[key] = package[key]
        deps = list(data.get("dependencies", {})) + list(data.get("workspace", {}).get("dependencies", {}))
        dev_deps = list(data.get("dev-dependencies", {}))
        if data.get("workspace", {}).get("members"):
            info["workspaces"] = data["workspace"]["members"]
    elif name == "pom.xml":
        m = re.search(r"<artifactId>([^<]+)</artifactId>", text)
        if m:
            info["name"] = m.group(1)
        deps = [f"{g}:{a}" for g, a in re.findall(
            r"<dependency>\s*<groupId>([^<]+)</groupId>\s*<artifactId>([^<]+)</artifactId>", text)]
    elif name.startswith("build.gradle"):
        deps = re.findall(r"(?:implementation|api|compileOnly|runtimeOnly|kapt|ksp)\s*\(?\s*['\"]([^'\":]+:[^'\":]+)", text)
        dev_deps = re.findall(r"test(?:Implementation|RuntimeOnly)\s*\(?\s*['\"]([^'\":]+:[^'\":]+)", text)
    elif name == "Gemfile":
        deps = re.findall(r"^\s*gem\s+['\"]([^'\"]+)", text, re.M)
    elif name.endswith(".csproj"):
        deps = re.findall(r'<PackageReference\s+Include="([^"]+)"', text)
    deps = [d for d in deps if d]
    dev_deps = [d for d in dev_deps if d]
    if deps:
        info["dependencies"] = sorted(set(deps))[:60]
    if dev_deps:
        info["devDependencies"] = sorted(set(dev_deps))[:60]
    return info


def find_frameworks(manifests):
    found = []
    names = []
    for m in manifests:
        if not is_aux(m["path"]):
            names += m.get("dependencies", []) + m.get("devDependencies", [])
    for dep in names:
        low = dep.lower()
        label = None
        for key, val in FRAMEWORKS.items():
            if low == key or low.startswith(key + "/"):
                label = val
                break
        if label is None:
            for key, val in FRAMEWORK_SUBSTRINGS.items():
                if key in low:
                    label = val
                    break
        if label and label not in found:
            found.append(label)
    return found


def find_infrastructure(files):
    found = []
    for f in files:
        base = f.split("/")[-1]
        label = INFRA_FILES.get(base)
        if label is None and (base.startswith("Dockerfile") or base.endswith(".Dockerfile")):
            label = "Docker"
        if label is None and f.endswith(".tf"):
            label = "Terraform"
        for prefix, val in INFRA_PREFIXES.items():
            if f.startswith(prefix):
                label = val
        if label and label not in found:
            found.append(label)
    return found


# ---------------------------------------------------------------- modules

def split_module(key, kind, files):
    """Split a module into its children: subdirectories, plus its own loose files."""
    prefix = "" if key == "." else key + "/"
    if kind == "rest":
        return None
    if kind == "files":
        # a Go package is a directory, so its files are never split apart
        go = sum(f.endswith(".go") for f in files) * 2 > len(files)
        return [(f, "file", [f]) for f in files] if 1 < len(files) <= 12 and not go else None
    if key.split("/")[-1] in AUX_DIRS:  # tests, examples, docs... stay one module
        return None
    subdirs, loose = defaultdict(list), []
    for f in files:
        rest = f[len(prefix):].split("/")
        (subdirs[prefix + rest[0]].append(f) if len(rest) > 1 else loose.append(f))
    if not subdirs:
        return split_module(key, "files", loose)
    parts = [(d, "dir", fs) for d, fs in subdirs.items()]
    if loose:
        parts.append((key, "files", loose))
    return parts


def partition_modules(code):
    """Start with the whole repo as one module and keep splitting the largest one
    while it holds more than 1/8 of the code, without exceeding MAX_MODULES.
    A module is a directory, the loose files of a directory, or a single file."""
    if not code:
        return []
    modules = [(".", "dir", sorted(code))]

    def size(m):
        return sum(code[f] for f in m[2])

    threshold = sum(code.values()) / 8
    for _ in range(200):
        modules.sort(key=lambda m: -size(m))
        for i, m in enumerate(modules):
            if size(m) <= threshold:
                break
            parts = split_module(*m)
            room = MAX_MODULES - len(modules) + 1
            if parts and len(parts) > room >= 2 and size(m) > 4 * threshold:
                # a module holding over half the code has too many children: group the smallest
                parts.sort(key=lambda p: -size(p))
                rest = [f for p in parts[room - 1:] for f in p[2]]
                parts = parts[:room - 1] + [(("" if m[0] == "." else m[0] + "/") + "*", "rest", rest)]
            if parts and len(parts) <= room:
                modules[i:i + 1] = parts
                break
        else:
            break
        if size(m) <= threshold:
            break
    modules.sort(key=lambda m: -size(m))
    return modules


def dir_index(file_module):
    """Map 'dir/' (root is '/') -> the module that holds the files directly inside it,
    else the files below it. Directories whose files span several modules map to None."""
    direct, below = defaultdict(set), defaultdict(set)
    for f, mod in file_module.items():
        parts = f.split("/")
        direct["/".join(parts[:-1]) + "/"].add(mod)
        for d in range(1, len(parts) - 1):
            below["/".join(parts[:d]) + "/"].add(mod)
    index = {d: (next(iter(m)) if len(m) == 1 else None) for d, m in below.items()}
    index.update({d: (next(iter(m)) if len(m) == 1 else None) for d, m in direct.items()})
    return index


def strip_jsonc(text):
    text = re.sub(r'("(?:\\.|[^"\\])*")|//[^\n]*|/\*.*?\*/', lambda m: m.group(1) or "", text, flags=re.S)
    return re.sub(r",(\s*[}\]])", r"\1", text)


class Resolver:
    """Map import strings to repo files or directories."""

    def __init__(self, root, files, code_files, manifests, warnings):
        self.files = set(files)
        self.noext = {}
        self.suffix = defaultdict(list)
        self.dirs = set()
        for f in code_files:
            stem = os.path.splitext(f)[0]
            self.noext.setdefault(stem, f)
            parts = stem.split("/")
            for d in range(1, len(parts)):
                self.dirs.add("/".join(parts[:d]))
            for k in range(1, len(parts) + 1):
                self.suffix["/".join(parts[-k:]).lower()].append(f)
            if parts[-1] in ("__init__", "index", "mod"):
                for k in range(1, len(parts)):
                    self.suffix["/".join(parts[-k - 1:-1]).lower()].append(f)
        self.go_modules = []   # (module path, dir)
        self.js_packages = {}  # package name -> dir
        self.crates = {}       # crate name -> src dir
        for m in manifests:
            d = os.path.dirname(m["path"])
            if m["type"] == "go" and m.get("name"):
                self.go_modules.append((m["name"], d))
            elif m["type"] == "npm" and m.get("name"):
                self.js_packages[m["name"]] = d
            elif m["type"] == "cargo" and m.get("name"):
                self.crates[m["name"].replace("-", "_")] = (d + "/src").lstrip("/")
        self.ts_paths = []     # (config dir, alias prefix, [target prefixes])
        for f in files:
            if f.split("/")[-1] in ("tsconfig.json", "jsconfig.json"):
                try:
                    opts = json.loads(strip_jsonc(read_text(root, f))).get("compilerOptions", {})
                except (ValueError, AttributeError):
                    continue
                d = os.path.dirname(f)
                base_url = posix(os.path.normpath(os.path.join(d, opts.get("baseUrl", "."))))
                for alias, targets in (opts.get("paths") or {}).items():
                    tgts = [posix(os.path.normpath(os.path.join(base_url, t.rstrip("*")))) for t in targets]
                    self.ts_paths.append((d, alias.rstrip("*"), tgts))

    def _file_or_dir(self, cand):
        cand = posix(os.path.normpath(cand)) if cand else ""
        if cand in ("", "."):
            return "/"  # the repo root as a directory
        if cand in self.files and language_of(cand):
            return cand
        if cand in self.noext:
            return self.noext[cand]
        if cand in self.dirs:
            return cand + "/"
        return None

    def _js_path(self, cand):
        cand = posix(os.path.normpath(cand))
        if cand in self.files:
            return cand
        stem = os.path.splitext(cand)[0]
        for c in (cand, stem):
            for ext in JS_EXTS:
                if c + ext in self.files:
                    return c + ext
                if c + "/index" + ext in self.files:
                    return c + "/index" + ext
        return cand + "/" if cand in self.dirs else None

    def _dotted(self, parts, importer):
        parts = [p for p in parts if p]
        for n in range(len(parts), 0, -1):
            if "/".join(parts[:n]) in self.dirs:  # a package directory at the repo root
                return "/".join(parts[:n]) + "/"
            hits = self.suffix.get("/".join(parts[:n]).lower())
            if not hits:
                continue
            idir = os.path.dirname(importer)
            if n == 1:  # a bare name: accept only top-level packages, siblings or src roots
                hits = [h for h in hits if h.count("/") == 0 or os.path.dirname(h) == idir
                        or (h.count("/") == 1 and os.path.splitext(h)[0].endswith(("/__init__", "/index", "/mod")))
                        or (h.split("/")[0] in ("src", "lib", "app", "pkg") and h.count("/") <= 2)]
                if not hits:
                    continue
            return max(hits, key=lambda h: len(os.path.commonprefix([h, importer])))
        return None

    def resolve(self, importer, lang, spec):
        d = os.path.dirname(importer)
        if lang in ("JavaScript", "TypeScript", "Vue", "Svelte", "Astro"):
            if spec.startswith("."):
                return self._js_path(os.path.join(d, spec))
            for cfg_dir, alias, targets in self.ts_paths:
                if alias and spec.startswith(alias) and (importer + "/").startswith((cfg_dir + "/").lstrip("/")):
                    for t in targets:
                        hit = self._js_path(os.path.join(t, spec[len(alias):]))
                        if hit:
                            return hit
            for name, pdir in self.js_packages.items():
                if spec == name or spec.startswith(name + "/"):
                    sub = spec[len(name):].lstrip("/")
                    for cand in (os.path.join(pdir, "src", sub), os.path.join(pdir, sub)):
                        hit = self._js_path(cand)
                        if hit and hit != "./":
                            return hit
                    return pdir + "/" if pdir else None
            return None
        if lang == "Python":
            if ":" in spec:  # "from base import name": prefer the submodule base.name
                base, name = spec.split(":", 1)
                sub = base + name if base.endswith(".") else f"{base}.{name}"
                hit = self.resolve(importer, lang, sub)
                if hit and hit != "/" and (not base.startswith(".") or hit != self.resolve(importer, lang, base)):
                    return hit
                spec = base
            if spec.startswith("."):
                dots = len(spec) - len(spec.lstrip("."))
                base = d.split("/") if d else []
                base = base[:len(base) - (dots - 1)] if dots > 1 else base
                rest = spec.lstrip(".").split(".") if spec.lstrip(".") else []
                return self._file_or_dir("/".join(base + rest))
            return self._dotted(spec.split("."), importer)
        if lang == "Go":
            for mod, mdir in self.go_modules:
                if spec == mod or spec.startswith(mod + "/"):
                    return self._file_or_dir(os.path.join(mdir, spec[len(mod):].lstrip("/")))
            return None
        if lang == "Rust":
            parts = spec.split("::")
            if parts[0] == "crate":
                dparts = d.split("/")
                idx = max((i for i, p in enumerate(dparts) if p == "src"), default=None)
                src = "/".join(dparts[:idx + 1]) if idx is not None else "src"
            elif parts[0] in self.crates:
                src = self.crates[parts[0]]
            else:
                return None
            for n in range(len(parts) - 1, 0, -1):
                hit = self._file_or_dir("/".join([src] + parts[1:n + 1]))
                if hit:
                    return hit
            return None
        if lang in ("C", "C++", "Objective-C", "Objective-C++"):
            hit = os.path.join(d, spec)
            if posix(os.path.normpath(hit)) in self.files:
                return posix(os.path.normpath(hit))
            return self._dotted(os.path.splitext(spec)[0].split("/"), importer)
        if lang == "Ruby":
            kind, path = spec
            if kind == "require_relative":
                return self._file_or_dir(os.path.join(d, path))
            return self._dotted(path.split("/"), importer) if "/" in path else None
        if lang == "PHP":
            return self._dotted(spec.split("\\"), importer)
        if lang in ("Java", "Kotlin", "Scala", "Groovy", "C#"):
            return self._dotted(spec.split("."), importer)
        return None


def extract_imports(lang, text):
    if lang == "Python":
        out = []
        for frm, paren_names, names, imp in PY_IMPORT.findall(text):
            if frm:
                # "from pkg import a, b": a and b may be submodules, so keep the names
                # ("pkg:a"); resolve() tries pkg.a first and falls back to pkg.
                listed = [n.split()[0] for n in (paren_names or names).split(",") if n.strip()]
                out += [f"{frm}:{n}" for n in listed] or [frm]
            else:
                out += [s.strip() for s in imp.split(",")]
        return out
    if lang in ("JavaScript", "TypeScript", "Vue", "Svelte", "Astro"):
        return [a or b or c for a, b, c in JS_IMPORT.findall(text)]
    if lang == "Go":
        out = GO_IMPORT_ONE.findall(text)
        for block in GO_IMPORT_BLOCK.findall(text):
            out += re.findall(r'"([^"]+)"', block)
        return out
    if lang == "Rust":
        return RUST_USE.findall(text)
    if lang in ("Java", "Kotlin", "Scala", "Groovy"):
        return JVM_IMPORT.findall(text)
    if lang == "C#":
        return CS_USING.findall(text)
    if lang in ("C", "C++", "Objective-C", "Objective-C++"):
        return C_INCLUDE.findall(text)
    if lang == "Ruby":
        return [(k, p) for k, p in RUBY_REQ.findall(text)]
    if lang == "PHP":
        return PHP_USE.findall(text)
    return []


def build_modules(root, files, code, manifests, warnings):
    file_module, modules = {}, []
    for key, kind, mfiles in partition_modules(code):
        langs = Counter()
        for f in mfiles:
            file_module[f] = key
            langs[language_of(f)] += code[f]
        modules.append({"id": key, "kind": kind,
                        "path": key if kind == "file" else (key[:-1] or ".") if kind == "rest"
                        else ("." if key == "." else key + "/"),
                        "files": len(mfiles), "bytes": sum(code[f] for f in mfiles),
                        "languages": [lang for lang, _ in langs.most_common(3)]})
    dirs = dir_index(file_module)

    code_list = sorted(code)
    stride = max(1, -(-len(code_list) // MAX_SCAN_FILES))
    scan = code_list[::stride]
    resolver = Resolver(root, files, code_list, manifests, warnings)
    edges = Counter()
    for path in scan:
        lang = language_of(path)
        src = file_module[path]
        for spec in extract_imports(lang, read_text(root, path)):
            target = resolver.resolve(path, lang, spec)
            if not target:
                continue
            dst = dirs.get(target) if target.endswith("/") else file_module.get(target)
            if dst and dst != src:
                edges[(src, dst)] += 1
    graph = {
        "edges": [{"from": a, "to": b, "imports": n} for (a, b), n in edges.most_common()],
        "filesScanned": len(scan),
        "codeFiles": len(code_list),
    }
    if code_list and not edges and len(modules) > 1:
        warnings.append("No import edges between modules were resolved; read the code to find how modules connect")
    if stride > 1:
        warnings.append(f"Large repo: scanned imports in {len(scan)} of {len(code_list)} code files (every {stride}th)")
    return modules, graph


# ---------------------------------------------------------------- docs, entry points, commands

def find_readme(files):
    cands = [f for f in files if "/" not in f and f.lower().startswith("readme")]
    cands.sort(key=lambda f: (not f.lower().endswith(".md"), len(f)))
    return cands[0] if cands else None


def parse_readme(root, rel):
    text = read_text(root, rel, 200_000)
    title, summary, headings = None, None, []
    para = []
    in_code = False
    for line in text.splitlines():
        s = line.strip()
        if s.startswith("```"):
            in_code = not in_code
            continue
        if in_code:
            continue
        m = re.match(r"^(#{1,3})\s+(.*)", s)
        if m:
            heading = re.sub(r"[*_`]|<[^>]+>", "", m.group(2)).strip()
            if m.group(1) == "#" and title is None and heading:
                title = heading
            elif heading:
                headings.append(heading)
            if para and summary is None:
                summary = " ".join(para)
            para = []
            continue
        if title is None and re.match(r"^[=\-]{3,}$", s) is None and s and not para and rel.endswith(".rst"):
            title = s
            continue
        if not s or s.startswith(("[!", "<", "!", "|", "=", "---", ">", "- ", "* ", "+ ")) or re.match(r"\d+\.\s", s):
            if para and summary is None:
                summary = " ".join(para)
            para = []
            continue
        para.append(s)
    if para and summary is None:
        summary = " ".join(para)
    if summary:
        summary = re.sub(r"[*`]", "", re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", summary))[:600]
    return {"path": rel, "title": title, "summary": summary, "headings": headings[:30],
            "excerpt": text[:4000]}


CMD_LANGS = {"", "bash", "sh", "shell", "console", "zsh", "shell-session", "sh-session",
             "powershell", "pwsh", "ps1", "cmd", "bat", "terminal"}


# A folder tree drawn in a code block ("├── src/  # app code") is not a command.
TREE_CHARS = set("│├└┌┐┘┬┴┼─|`")
# "npm run dev   # starts on :3000" -> "npm run dev"
TRAILING_COMMENT = re.compile(r"\s{2,}#.*$")


def classify(cmd):
    c = " " + cmd.lower() + " "
    if re.search(r"\b(pytest|tox|nox|jest|vitest|rspec|ctest|phpunit|mocha|playwright test)\b", c) or \
            re.search(r"\btest\b", c) or "go test" in c or "cargo test" in c:
        return "test"
    if "venv" in c or (re.search(r"\b(install|i|ci|add|sync|get|clone|bootstrap|setup|restore)\b", c) and
                       re.search(r"\b(pip|pip3|npm|pnpm|yarn|bun|uv|poetry|go|cargo|bundle|gem|composer|brew|apt|apt-get|git|dotnet|mix|conda|pipx)\b", c)):
        return "install"
    if re.search(r"\b(build|compile)\b", c) and not re.search(r"\b(up|serve|start)\b", c):
        return "build"
    if re.search(r"\b(run|start|serve|dev|up|watch|exec|uvicorn|gunicorn|flask|node|deno|python|python3|docker)\b", c) or c.strip().startswith("./"):
        return "run"
    return None


def readme_commands(root, rel):
    text = read_text(root, rel, 200_000)
    out = []
    for lang, body in re.findall(r"```[ \t]*([\w+-]*)[^\n]*\n(.*?)```", text, re.S):
        lang = lang.lower()
        if lang not in CMD_LANGS:
            continue
        prompt_only = lang in ("console", "shell-session", "sh-session", "terminal") or \
            any(ln.lstrip().startswith("$ ") for ln in body.splitlines())
        for line in body.splitlines():
            s = line.strip()
            if prompt_only:
                if not s.startswith("$ "):
                    continue
                s = s[2:].strip()
            if not s or s.startswith(("#", "//", "REM ")) or s[0] in TREE_CHARS or len(s) > 120:
                continue
            s = TRAILING_COMMENT.sub("", s)
            kind = classify(s)
            if kind:
                out.append((kind, s))
    return out


def manifest_commands(root, files, manifests):
    out = []
    root_manifests = {m["path"]: m for m in manifests if "/" not in m["path"]}
    fileset = set(files)
    pkg = root_manifests.get("package.json")
    if pkg:
        pm = "npm"
        for lock, name in (("pnpm-lock.yaml", "pnpm"), ("yarn.lock", "yarn"), ("bun.lockb", "bun"), ("bun.lock", "bun")):
            if lock in fileset:
                pm = name
        out.append(("install", f"{pm} install"))
        scripts = pkg.get("scripts", {})
        for script, kind in (("dev", "run"), ("start", "run"), ("test", "test"), ("build", "build")):
            if script in scripts and "no test specified" not in scripts[script]:
                # `bun test` is bun's own runner, so bun needs `bun run test`
                out.append((kind, f"{pm} test" if script == "test" and pm != "bun" else f"{pm} run {script}"))
    if "requirements.txt" in root_manifests:
        out.append(("install", "pip install -r requirements.txt"))
    if "pyproject.toml" in root_manifests:
        if "uv.lock" in fileset:
            out.append(("install", "uv sync"))
        elif "poetry.lock" in fileset:
            out.append(("install", "poetry install"))
        else:
            out.append(("install", "pip install -e ."))
        for name in root_manifests["pyproject.toml"].get("scripts", {}):
            out.append(("run", name))
    if any(f.split("/")[-1] in ("conftest.py", "pytest.ini") for f in files) or \
            root_manifests.get("pyproject.toml", {}).get("pytestConfigured"):
        out.append(("test", "pytest"))
    if "go.mod" in root_manifests:
        out += [("install", "go mod download"), ("build", "go build ./..."), ("test", "go test ./...")]
    if "Cargo.toml" in root_manifests:
        out += [("build", "cargo build"), ("test", "cargo test")]
        if any(f == "src/main.rs" or f.startswith("src/bin/") for f in files):
            out.append(("run", "cargo run"))
    if "pom.xml" in root_manifests:
        out += [("install", "mvn install"), ("test", "mvn test")]
    if "build.gradle" in root_manifests or "build.gradle.kts" in root_manifests:
        g = "./gradlew" if "gradlew" in fileset else "gradle"
        out += [("build", f"{g} build"), ("test", f"{g} test")]
    if "Gemfile" in root_manifests:
        out.append(("install", "bundle install"))
    if "Makefile" in fileset:
        targets = re.findall(r"^([A-Za-z][\w-]*)\s*:(?!=)", read_text(root, "Makefile"), re.M)
        kinds = {"install": "install", "setup": "install", "deps": "install", "test": "test",
                 "check": "test", "run": "run", "dev": "run", "start": "run", "serve": "run", "build": "build"}
        for t in dict.fromkeys(targets):
            if t in kinds:
                out.append((kinds[t], f"make {t}"))
    for f in ("docker-compose.yml", "docker-compose.yaml", "compose.yml", "compose.yaml"):
        if f in fileset:
            out.append(("run", "docker compose up"))
            break
    return out


def find_entry_points(root, files, manifests):
    out = []
    fileset = set(files)
    for m in manifests:
        d = os.path.dirname(m["path"])
        if is_aux(m["path"]):
            continue
        if m["type"] == "npm":
            targets = []
            if isinstance(m.get("main"), str):
                targets.append(("package.json main", m["main"]))
            b = m.get("bin")
            if isinstance(b, str):
                targets.append(("package.json bin", b))
            elif isinstance(b, dict):
                targets += [(f"package.json bin '{k}'", v) for k, v in b.items() if isinstance(v, str)]
            for reason, t in targets:
                p = posix(os.path.normpath(os.path.join(d, t)))
                out.append({"path": p, "reason": f"{m['path']}: {reason}", "exists": p in fileset})
        if m["type"] == "python":
            for name, target in m.get("scripts", {}).items():
                out.append({"path": None, "reason": f"{m['path']}: console script '{name}' -> {target}"})
    conventional = []
    for f in files:
        base = f.split("/")[-1]
        if is_aux(f):
            continue
        if base in ENTRY_NAMES and f.count("/") <= 3:
            conventional.append({"path": f, "reason": "conventional entry-point file name"})
        if base.startswith("Dockerfile"):
            for line in read_text(root, f).splitlines():
                if re.match(r"^\s*(CMD|ENTRYPOINT)\b", line):
                    out.append({"path": f, "reason": f"Dockerfile: {line.strip()[:120]}"})
    conventional.sort(key=lambda e: (e["path"].count("/"), e["path"]))  # shallowest first
    seen, uniq = set(), []
    for e in out + conventional:
        key = (e["path"], e["reason"])
        if key not in seen:
            seen.add(key)
            uniq.append(e)
    return uniq[:20]


def build_tree(files, depth=2, cap=150):
    counts = Counter()
    for f in files:
        parts = f.split("/")
        for d in range(1, min(len(parts), depth + 1)):
            counts["/".join(parts[:d]) + "/"] += 1
    entries = [{"path": p, "files": n} for p, n in sorted(counts.items())]
    entries += [{"path": f} for f in files if "/" not in f]
    entries.sort(key=lambda e: e["path"].lower())
    top = [e for e in entries if e["path"].rstrip("/").count("/") == 0]
    deeper = [e for e in entries if e["path"].rstrip("/").count("/") > 0]
    result = sorted((top + deeper)[:cap], key=lambda e: e["path"].lower())
    return result, len(entries) > cap


def analyze(root):
    root = os.path.abspath(root)
    warnings = []
    sizes, truncated, used_git = list_files(root)
    files = list(sizes)
    if truncated:
        warnings.append(f"File listing stopped at {MAX_LIST_FILES} files; statistics are partial")
    if not files:
        warnings.append("Repository has no files")

    code ={f: sizes[f] for f in files if language_of(f)}
    lang_bytes, lang_files = Counter(), Counter()
    for f, s in code.items():
        lang_bytes[language_of(f)] += s
        lang_files[language_of(f)] += 1
    total = sum(lang_bytes.values()) or 1
    languages = [{"name": lang, "files": lang_files[lang], "bytes": b, "percent": round(100 * b / total, 1)}
                 for lang, b in lang_bytes.most_common()]
    if not code:
        warnings.append("No source code files recognised")

    manifest_paths = [f for f in files if manifest_type(f.split("/")[-1]) and f.count("/") <= 3]
    manifest_paths.sort(key=lambda f: (f.count("/"), f))
    manifests = [parse_manifest(root, f, warnings) for f in manifest_paths[:40]]
    if not manifests:
        warnings.append("No package manifest found (package.json, pyproject.toml, go.mod, Cargo.toml, ...)")

    modules, graph = build_modules(root, files, code, manifests, warnings)

    readme_path = find_readme(files)
    readme = parse_readme(root, readme_path) if readme_path else None
    if not readme:
        warnings.append("No README at repo root; describe the project from manifests and code")

    commands = {"install": [], "run": [], "test": [], "build": []}
    found = [(k, c, readme_path) for k, c in (readme_commands(root, readme_path) if readme_path else [])]
    found += [(k, c, "manifest") for k, c in manifest_commands(root, files, manifests)]
    for kind, cmd, source in found:
        if len(commands[kind]) < 6 and cmd not in [c["cmd"] for c in commands[kind]]:
            commands[kind].append({"cmd": cmd, "source": source})

    test_files = [f for f in files if TEST_FILE_RE.match(f.split("/")[-1])]
    test_dirs = sorted({"/".join(f.split("/")[:i + 1]) + "/" for f in files
                        for i, p in enumerate(f.split("/")[:-1]) if p in TEST_DIR_NAMES and i < 3})
    contributing = [f for f in files if f.split("/")[-1].upper().startswith("CONTRIBUTING") and f.count("/") <= 1]
    licenses = [f for f in files if "/" not in f and re.match(r"(?i)^(license|licence|copying)", f)]

    description = next((m["description"] for m in manifests if m.get("description")), None)
    if not description and readme:
        description = readme.get("summary")
    name = next((m["name"] for m in manifests if "/" not in m["path"] and m.get("name")), None)
    tree, tree_truncated = build_tree(files)
    try:
        theme = ui_theme.repo_theme(root, files)
    except Exception as e:  # colours are a nicety: never fail the analysis over them
        theme = None
        warnings.append(f"Could not read the UI colours ({e}); the video uses the default theme")

    return {
        "schemaVersion": 1,
        "repo": {
            "name": name or os.path.basename(root),
            "directory": os.path.basename(root),
            "description": description,
            "git": used_git,
            "url": remote_url(root),
        },
        "stats": {"files": len(files), "codeFiles": len(code), "truncated": truncated},
        "languages": languages,
        "manifests": manifests,
        "frameworks": find_frameworks(manifests),
        "infrastructure": find_infrastructure(files),
        "entryPoints": find_entry_points(root, files, manifests),
        "modules": modules,
        "dependencyGraph": graph,
        "tree": tree,
        "treeTruncated": tree_truncated,
        "readme": readme,
        "commands": commands,
        "tests": {"files": len(test_files), "dirs": test_dirs[:10], "examples": test_files[:5]},
        "contributing": contributing[0] if contributing else None,
        "license": licenses[0] if licenses else None,
        "theme": theme,
        "warnings": warnings,
    }


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("repo", help="path to the repository to analyze")
    ap.add_argument("-o", "--output", help="write JSON here instead of stdout")
    args = ap.parse_args()
    if not os.path.isdir(args.repo):
        print(f"error: not a directory: {args.repo}", file=sys.stderr)
        return 2
    result = json.dumps(analyze(args.repo), indent=2, ensure_ascii=False)
    if args.output:
        os.makedirs(os.path.dirname(os.path.abspath(args.output)), exist_ok=True)
        with open(args.output, "w", encoding="utf-8") as f:
            f.write(result + "\n")
        print(f"wrote {args.output}", file=sys.stderr)
    else:
        sys.stdout.reconfigure(encoding="utf-8")
        print(result)
    return 0


if __name__ == "__main__":
    sys.exit(main())
