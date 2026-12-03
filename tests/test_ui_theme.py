"""Tests for scripts/ui_theme.py: reading a project's UI colours and keeping them readable."""
import json
import os
import re
import subprocess
import sys

import pytest
from conftest import ROOT, SCRIPTS, minimal_storyboard

import analyze_repo
import ui_theme
from validate_storyboard import validate


def theme_of(make_repo, files):
    root = make_repo(files)
    found = ui_theme.repo_theme(root, list(files))
    return found and found["video"], found


def assert_readable(theme):
    assert ui_theme.problems(theme) == []
    under = ui_theme.backdrops(theme)
    assert min(ui_theme.contrast(theme["text"], b) for b in under) >= ui_theme.TARGET["text"]
    assert min(ui_theme.contrast(theme["muted"], b) for b in under) >= ui_theme.TARGET["other"]
    for c in [theme["accent"]] + theme["palette"]:
        assert min(ui_theme.contrast(c, b) for b in ui_theme.backdrops(theme, glows=False)) >= ui_theme.TARGET["other"]
        assert ui_theme.contrast(c, theme["onAccent"]) >= ui_theme.TARGET["other"]
    sb = minimal_storyboard()
    sb["settings"]["theme"] = theme
    assert validate(sb) == []


def hue(color):
    return ui_theme.hls(color)[0] * 360


# Hansa-style design tokens: light :root, dark html.dark, semantic names.
LEDGER_CSS = """
@import "tailwindcss";
:root {
  --bg-primary: #faf7f2; --bg-secondary: #f3efe7; --bg-card: #ffffff; --border: #e2dcce;
  --text: #1c1b17; --text-secondary: #55503f; --text-muted: #8a8574;
  --primary: #0f6e56; --accent: var(--primary); --warning: #854f0b; --danger: #993c1d; --info: #185fa5;
}
html.dark {
  --bg-primary: #171511; --bg-card: #211e18; --text: #ede9e1; --primary: #4db890;
}
body { background: var(--bg-primary); color: var(--text); }
"""


def test_css_design_tokens(make_repo):
    theme, found = theme_of(make_repo, {"web/src/app/globals.css": LEDGER_CSS})
    assert found["sources"] == ["web/src/app/globals.css"]
    assert theme["mode"] == "light"  # the UI's default look, not its dark variant
    assert theme["background"][1] == "#faf7f2"
    assert theme["surface"] == "#ffffff"
    assert theme["text"] == "#1c1b17" and theme["muted"] == "#55503f"
    assert theme["accent"] == "#0f6e56"  # --primary, also reached through var(--primary)
    assert {"#185fa5", "#993c1d"} <= set(theme["palette"])
    assert theme["onAccent"] == "#ffffff"
    assert_readable(theme)


def test_shadcn_hsl_triplets_and_dark_default(make_repo):
    css = """@tailwind base;
@layer base {
  :root { --background: 222 47% 7%; --foreground: 210 40% 98%; --card: 222 47% 11%;
          --primary: 263 85% 66%; --primary-foreground: 0 0% 100%; --muted-foreground: 215 20% 70%;
          --destructive: 0 84% 60%; --ring: 263 85% 66%; }
  .light { --background: 0 0% 100%; --foreground: 222 47% 7%; }
}"""
    theme, _ = theme_of(make_repo, {"app/globals.css": css})
    assert theme["mode"] == "dark"
    assert ui_theme.luminance(ui_theme.from_hex(theme["background"][1])) < 0.02
    assert 255 <= hue(theme["accent"]) <= 270  # violet primary
    assert_readable(theme)


def test_tailwind_v4_oklch_theme(make_repo):
    css = "@import 'tailwindcss';\n@theme {\n  --color-brand-500: oklch(0.63 0.19 150);\n  --color-brand-900: oklch(0.3 0.08 150);\n}\n"
    theme, _ = theme_of(make_repo, {"src/index.css": css})
    assert 130 <= hue(theme["accent"]) <= 160  # green from oklch hue 150
    assert len(theme["palette"]) >= 4  # one brand hue, filled with related hues
    assert_readable(theme)


def test_tailwind_config_and_classes(make_repo):
    config = """module.exports = {
  theme: { extend: { colors: {
    brand: { DEFAULT: '#e8590c', 50: '#fff4e6', 900: '#7a2e05' },
    ink: '#101418',
  } } },
};"""
    page = '<div className="bg-sky-600 text-white">x</div>' * 3
    theme, found = theme_of(make_repo, {"tailwind.config.js": config, "src/App.jsx": page})
    assert theme["mode"] == "light"  # dark "ink" text means a light UI
    assert 20 <= hue(theme["accent"]) <= 30
    assert any(190 <= hue(c) <= 210 for c in theme["palette"])  # sky from the classes
    assert "tailwind.config.js" in found["sources"]
    assert_readable(theme)


def test_mui_theme_file_with_dark_mode(make_repo):
    ts = """import { createTheme } from '@mui/material/styles';
export const theme = createTheme({
  palette: {
    mode: 'dark',
    primary: { main: '#1976d2', light: '#42a5f5' },
    secondary: { main: '#9c27b0' },
    background: { default: '#0a1929', paper: '#132f4c' },
    text: { primary: '#ffffff', secondary: '#b2bac2' },
  },
});"""
    theme, _ = theme_of(make_repo, {"src/theme.ts": ts})
    assert theme["mode"] == "dark"
    assert theme["background"][1] == "#0a1929" and theme["surface"] == "#132f4c"
    assert 205 <= hue(theme["accent"]) <= 215
    assert any(285 <= hue(c) <= 295 for c in theme["palette"])
    assert_readable(theme)


def test_chart_palette_constants_and_manifest(make_repo):
    ts = 'export const CHART_COLORS = [\n  "#0f6e56", // forest\n  "#993556",\n];\nexport const CHART_INFO = "#185fa5";\n'
    manifest = json.dumps({"name": "x", "theme_color": "#c2185b", "background_color": "#ffffff"})
    theme, _ = theme_of(make_repo, {"src/lib/chartTheme.ts": ts, "public/manifest.json": manifest})
    assert theme["mode"] == "light"
    assert 330 <= hue(theme["accent"]) <= 345  # theme_color is the brand
    assert {"#0f6e56", "#185fa5"} <= set(theme["palette"])
    assert_readable(theme)


def test_stock_and_demo_files_are_ignored(make_repo):
    files = {
        "public/next.svg": '<svg><path fill="#000"/></svg>',
        "public/vercel.svg": '<svg><path fill="#ff0000"/></svg>',
        "static/css/bootstrap.min.css": ":root{--primary:#0d6efd}",
        "examples/demo/style.css": ":root{--primary:#ff00ff}",
        "tests/fixtures/app.css": ":root{--brand:#00ff00}",
        "main.go": "package main\n",
    }
    assert theme_of(make_repo, files) == (None, None)


def test_no_ui_means_no_theme(make_repo):
    a = analyze_repo.analyze(make_repo({"main.go": "package main\n", "go.mod": "module x\n", "README.md": "# x\n"}))
    assert a["theme"] is None


def test_logo_svg_alone_is_enough(make_repo):
    svg = '<svg viewBox="0 0 10 10"><rect fill="#6c47ff"/><path stroke="#ffb800"/></svg>'
    theme, found = theme_of(make_repo, {"assets/logo.svg": svg, "cmd/main.go": "package main\n"})
    assert found["sources"] == ["assets/logo.svg"]
    assert 250 <= hue(theme["accent"]) <= 260
    assert_readable(theme)


def test_camel_case_vars_and_component_overrides(make_repo):
    css = """:root, .dropdown {
  --primaryColor: #25272d; --primaryTxtColor: #fff; --accentColor: #1055c9;
  --surfaceColor: #fff; --surfaceTxtColor: #25272d; --surfaceTxtHintColor: #687278;
  --dangerColor: #c33751; --tooltipSurfaceColor: #25272d;
}
[data-color-scheme="dark"] { --surfaceColor: #1b1b1b; --surfaceTxtColor: #ebebeb; }
html .accent-surface { --surfaceColor: var(--accentColor); }
"""
    theme, _ = theme_of(make_repo, {"ui/src/css/vars.css": css})
    assert theme["mode"] == "light" and theme["background"][1] == "#ffffff"
    assert theme["text"] == "#25272d"  # surfaceTxtColor; primaryTxtColor is text drawn on the primary colour
    assert theme["accent"] == "#25272d"  # a near-black primary leads a monochrome UI
    assert theme["palette"][1] == "#1055c9"  # then the accent colour, before the alert red
    assert_readable(theme)


def test_alert_colours_do_not_lead(make_repo):
    css = ":root { --background: #ffffff; --foreground: #111111; --destructive: #e11d48; --link: #2563eb; }"
    theme, _ = theme_of(make_repo, {"globals.css": css})
    assert theme["accent"] == "#2563eb"
    assert any(abs(hue(c) - hue("#e11d48")) < 3 for c in theme["palette"][1:])


@pytest.mark.parametrize("name,role", [
    ("--background", "bg"), ("--bg-primary", "bg"), ("--card", "surface"), ("--bg-card", "surface"),
    ("--bg-secondary", "surface"), ("--muted", "surface"), ("--foreground", "text"), ("--text", "text"),
    ("--muted-foreground", "muted"), ("--text-secondary", "muted"), ("--primary", "accent"),
    ("--primary-foreground", None), ("--primaryTxtColor", None), ("--txtPrimaryColor", "text"),
    ("--color-brand-500", "accent"), ("--destructive", "status"), ("--ring", None), ("--border", None),
    ("--interactive", "accent"), ("--tooltipSurfaceColor", None), ("--chart-1", "any"),
])
def test_roles(name, role):
    assert ui_theme.role_of(name)[0] == role


@pytest.mark.parametrize("bg,primary", [("#ffffff", "#ffe600"), ("#000000", "#0a0a40"), ("#808080", "#7f7f7f"),
                                        ("#fffbe6", "#fff200"), ("#0b0b0b", "#1a1a1a")])
def test_hard_colours_are_made_readable(make_repo, bg, primary):
    css = f":root {{ --background: {bg}; --foreground: #888888; --primary: {primary}; --secondary: #9a9a00; }}"
    theme, _ = theme_of(make_repo, {"style.css": css})
    assert theme is not None
    assert_readable(theme)


@pytest.mark.parametrize("value,expected", [
    ("#abc", "#aabbcc"), ("#11223340", None), ("rgb(255, 0, 0)", "#ff0000"), ("rgb(0 128 255 / 0.9)", "#0080ff"),
    ("rgba(0,0,0,0.2)", None), ("hsl(120, 100%, 25%)", "#008000"), ("oklch(0.628 0.2577 29.23)", "#ff0000"),
    ("oklch(62.8% 0.2577 29.23)", "#ff0000"), ("var(--x)", None), ("transparent", None),
])
def test_parse_color(value, expected):
    assert ui_theme.parse_color(value) == expected


def test_shadcn_triplet_only_where_allowed():
    assert ui_theme.parse_color("0 0% 100%", bare_triplet=True) == "#ffffff"
    assert ui_theme.parse_color("0 0% 100%") is None


def test_default_matches_the_template():
    source = open(os.path.join(ROOT, "assets", "remotion", "src", "theme.ts"), encoding="utf-8").read()
    block = re.search(r"DEFAULT_THEME: Theme = \{(.*?)\n\};", source, re.S).group(1)
    assert re.findall(r"#[0-9a-f]{6,8}", block) == re.findall(r"#[0-9a-f]{6,8}", json.dumps(ui_theme.DEFAULT))
    assert ui_theme.problems(ui_theme.DEFAULT) == []


def test_validator_rejects_unreadable_theme():
    sb = minimal_storyboard()
    sb["settings"]["theme"] = dict(ui_theme.DEFAULT, text="#2a2a70", mode="sunny")
    errors = validate(sb)
    assert any("mode: must be one of" in e for e in errors)
    sb["settings"]["theme"]["mode"] = "dark"
    errors = validate(sb)
    assert any(e.startswith("settings.theme: text #2a2a70 has contrast") for e in errors)
    sb["settings"]["theme"] = dict(ui_theme.DEFAULT, onAccent="#ffffff")
    assert any("onAccent #ffffff is hard to read" in e for e in validate(sb))
    sb["settings"]["theme"] = dict(ui_theme.DEFAULT, palette=["red"])
    assert any("does not match pattern" in e for e in validate(sb))


def test_command_line(make_repo):
    root = make_repo({"src/app.css": LEDGER_CSS, "node_modules/x/y.css": ":root{--primary:#ff0000}"})
    r = subprocess.run([sys.executable, os.path.join(SCRIPTS, "ui_theme.py"), root], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    assert json.loads(r.stdout)["video"]["accent"] == "#0f6e56"
