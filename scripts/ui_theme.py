#!/usr/bin/env python3
"""Find the colours a project's own UI uses and turn them into a readable video theme.

    python ui_theme.py path/to/repo          # print the theme (or null) as JSON

Sources, strongest first: CSS custom properties (including Tailwind v4 @theme, shadcn
HSL triplets and oklch()) and Sass/Less variables, theme and token files (tailwind.config, MUI, Chakra, JSON
design tokens), web manifests and <meta name="theme-color">, SVG logos, Tailwind
palette classes, and hex colours repeated across styles and components. Names decide
roles: background, surface, text, muted, and accents (primary, brand, accent, ...).

The theme keeps the UI's light or dark look, then moves any colour that would be hard
to read until it passes WCAG contrast (text 7:1, everything else 4.5:1). analyze_repo.py
puts it in the analysis as "theme"; a repo with no UI gets null and the video uses
DEFAULT. validate_storyboard.py calls problems() on settings.theme. Standard library only.
"""
import colorsys
import json
import math
import os
import re
import sys

# The template's own bright theme, used when a repo has no UI. Keep in sync with
# DEFAULT_THEME in assets/remotion/src/theme.ts (a test checks this).
DEFAULT = {
    "mode": "dark",
    "background": ["#1d1654", "#16206a", "#0b3460"],
    "glow": ["#b18cff59", "#3ee0ff47"],
    "surface": "#231f5c",
    "text": "#ffffff",
    "muted": "#c9cdf5",
    "accent": "#ffc93c",
    "onAccent": "#14104a",
    "palette": ["#3ee0ff", "#b18cff", "#ff6fb1", "#4ef08a", "#ffc93c", "#ff9a52"],
}
TARGET = {"text": 7.0, "other": 4.5}   # what build() aims for
MINIMUM = {"text": 4.5, "other": 3.0}  # what problems() accepts in a hand-edited theme

STYLE_EXTS = {".css", ".scss", ".sass", ".less", ".pcss", ".styl"}
MARKUP_EXTS = {".html", ".htm", ".vue", ".svelte", ".astro", ".jsx", ".tsx",
               ".heex", ".eex", ".leex", ".erb", ".jinja", ".jinja2", ".j2", ".hbs", ".handlebars", ".twig",
               ".njk", ".liquid", ".razor", ".cshtml"}
THEME_FILE = re.compile(r"(?i)^(tailwind\.config|[\w-]*(theme|colou?rs?|palette|tokens?|brand)[\w-]*)"
                        r"(\.[\w-]+)*\.(js|cjs|mjs|ts|cts|mts|jsx|tsx|json)$")
MANIFEST_FILE = re.compile(r"(?i)^(manifest|site)\.(webmanifest|json)$")
# The project's own logo and its variants (logo-dark.svg, favicon.svg), not partner logos (logo-acme.svg) or UI icons
LOGO_FILE = re.compile(r"(?i)^(logo|brand|favicon|logomark|wordmark|icon|mark)([-_.](light|dark|white|black|mono|color|colour|"
                       r"full|small|large|sm|lg|icon|mark|symbol|wordmark|text|type|horizontal|vertical|square|round|"
                       r"inverse|inverted|primary|\d+(x\d+)?))*\.svg$")
# Stock files from project templates and libraries: they say nothing about this project.
STOCK = re.compile(r"(?i)(^|/)(next|vercel|vite|react|svelte|nuxt|astro|file|globe|window|turborepo|"
                   r"deno|electron|tauri|angular)\.svg$|(^|/)_?([\w]+[-_])?(bootstrap|bulma|foundation|normalize|reset|"
                   r"sanitize|prism|highlight|hljs|pygments|syntax|codemirror|monaco|github-markdown|font-?awesome|"
                   r"animate|swagger-ui)[\w.-]*\.(s?css|less|styl)$|\.min\.(css|js)$"
                   r"|(^|/)(vendors?|third[_-]party|bower_components|font-?awesome|fonts)/")
# (theme_color, background_color) as Vue CLI and Create React App leave them.
STOCK_MANIFESTS = {("#4dba87", "#000000"), ("#000000", "#ffffff")}
# Email templates style mail, not the app.
EMAIL = re.compile(r"(?i)(^|/|[_.-])(e?mails?|mailers?|newsletters?)([/_.-])")
# Demo, test and fixture UIs are not the project's own look (docs sites are: they carry the brand).
NOT_PRODUCT = {"test", "tests", "__tests__", "spec", "specs", "testing", "e2e", "examples", "example", "_examples",
               "samples", "sample", "fixtures", "__fixtures__", "benchmarks", "storybook-static", "coverage"}
MAX_FILES = 400
MAX_BYTES = 200_000

HEX = re.compile(r"#([0-9a-fA-F]{8}|[0-9a-fA-F]{6}|[0-9a-fA-F]{3,4})\b")
FUNC = re.compile(r"\b(rgba?|hsla?|oklch)\(\s*([^()]*)\)", re.I)
TRIPLET = re.compile(r"^\s*(-?[\d.]+)(?:deg)?\s+([\d.]+)%\s+([\d.]+)%\s*(?:/\s*[\d.]+%?\s*)?$")
# a reference to another variable: var(--x), Sass $x or Less @x
REF = re.compile(r"var\(\s*(--[\w-]+)[^()]*\)|(?<![\w-])([$@][\w-]+)")
VARIABLE = re.compile(r"^(--|[$@])[\w-]+$")
# Sass/Less colour functions: the result is a shade of another colour, not a colour of its own
SHADE_FN = re.compile(r"(?i)(?<![\w-])(color-mix|darken|lighten|saturate|desaturate|adjust-hue|adjust-color|scale-color|"
                      r"change-color|shade|tint|fade|fadein|fadeout|spin|mix|transparentize|opacify|color\.\w+)\(")
DARK_SELECTOR = re.compile(r"(?i)(\.dark\b|dark-+mode|theme-+dark|dark-+theme|\[data-(?:theme|mode|color-scheme|bs-theme)=['\"]?dark"
                           r"|prefers-color-scheme:\s*dark|:root\.dark|\bdark\]|\.dark-theme)")
LIGHT_SELECTOR = re.compile(r"(?i)(\.light\b|light-+mode|theme-+light|light-+theme|\[data-(?:theme|mode|color-scheme|bs-theme)=['\"]?light"
                            r"|prefers-color-scheme:\s*light)")
# Tailwind palette class -> shade 600 of that colour (Tailwind v3 values).
TAILWIND_600 = {
    "red": "#dc2626", "orange": "#ea580c", "amber": "#d97706", "yellow": "#ca8a04", "lime": "#65a30d",
    "green": "#16a34a", "emerald": "#059669", "teal": "#0d9488", "cyan": "#0891b2", "sky": "#0284c7",
    "blue": "#2563eb", "indigo": "#4f46e5", "violet": "#7c3aed", "purple": "#9333ea", "fuchsia": "#c026d3",
    "pink": "#db2777", "rose": "#e11d48",
}
TAILWIND_CLASS = re.compile(r"\b(?:bg|text|border|from|via|to|ring|fill|stroke|outline|decoration|accent)-("
                            + "|".join(TAILWIND_600) + r")-(\d{2,3})\b")

# --- colour maths ---------------------------------------------------------------------


def clamp(x, lo=0.0, hi=1.0):
    return max(lo, min(hi, x))


def to_hex(rgb):
    return "#" + "".join(f"{int(round(clamp(c) * 255)):02x}" for c in rgb)


def from_hex(h):
    h = h.lstrip("#")
    if len(h) in (3, 4):
        h = "".join(c * 2 for c in h)
    return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))


def alpha_of(h):
    h = h.lstrip("#")
    if len(h) == 4:
        return int(h[3] * 2, 16) / 255
    return int(h[6:8], 16) / 255 if len(h) == 8 else 1.0


def luminance(rgb):
    lin = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in rgb]
    return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]


def contrast(a, b):
    la, lb = sorted((luminance(from_hex(a)), luminance(from_hex(b))), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def mix(a, b, t):
    """a moved t of the way to b (both hex)."""
    ra, rb = from_hex(a), from_hex(b)
    return to_hex([ra[i] + (rb[i] - ra[i]) * t for i in range(3)])


def blend(base, overlay):
    """Composite an #rrggbbaa overlay on an opaque base."""
    return mix(base, "#" + overlay.lstrip("#")[:6], alpha_of(overlay))


def hls(h):
    return colorsys.rgb_to_hls(*from_hex(h))


def chroma(h):
    rgb = from_hex(h)
    return max(rgb) - min(rgb)


def is_neutral(h):
    return chroma(h) < 0.12 or hls(h)[2] < 0.15


def hue_gap(a, b):
    d = abs(hls(a)[0] - hls(b)[0]) * 360
    return min(d, 360 - d)


def oklch_to_hex(L, C, H):
    a, b = C * math.cos(math.radians(H)), C * math.sin(math.radians(H))
    lv = (L + 0.3963377774 * a + 0.2158037573 * b) ** 3
    mv = (L - 0.1055613458 * a - 0.0638541728 * b) ** 3
    sv = (L - 0.0894841775 * a - 1.2914855480 * b) ** 3
    lin = (4.0767416621 * lv - 3.3077115913 * mv + 0.2309699292 * sv,
           -1.2684380046 * lv + 2.6097574011 * mv - 0.3413193965 * sv,
           -0.0041960863 * lv - 0.7034186147 * mv + 1.7076147010 * sv)
    return to_hex([12.92 * c if c <= 0.0031308 else 1.055 * clamp(c) ** (1 / 2.4) - 0.055 for c in lin])


def _num(s, scale=1.0):
    s = s.strip()
    return float(s[:-1]) / 100 * scale if s.endswith("%") else float(s.rstrip("deg") or 0)


def parse_color(value, bare_triplet=False):
    """First opaque colour in a CSS value, as #rrggbb, or None."""
    m = HEX.search(value)
    f = FUNC.search(value)
    if f and (not m or f.start() < m.start()):
        kind, args = f.group(1).lower(), [p for p in re.split(r"[\s,/]+", f.group(2).strip()) if p]
        try:
            if len(args) >= 4 and _num(args[3], 1) < 0.5:
                return None
            if kind.startswith("rgb") and len(args) >= 3:
                return to_hex([_num(p, 255) / 255 if p.endswith("%") else float(p) / 255 for p in args[:3]])
            if kind.startswith("hsl") and len(args) >= 3:
                return to_hex(colorsys.hls_to_rgb(_num(args[0]) / 360 % 1, _num(args[2], 1), _num(args[1], 1)))
            if kind == "oklch" and len(args) >= 3:
                L = _num(args[0], 1) if args[0].endswith("%") else float(args[0])
                return oklch_to_hex(L, float(args[1]), _num(args[2]))
        except ValueError:
            return None
        return None
    if m:
        return None if alpha_of(m.group()) < 0.5 else to_hex(from_hex(m.group()))
    t = TRIPLET.match(value) if bare_triplet else None
    if t:  # shadcn/ui style "222.2 47.4% 11.2%"
        return to_hex(colorsys.hls_to_rgb(float(t.group(1)) / 360 % 1, float(t.group(3)) / 100, float(t.group(2)) / 100))
    return None


# --- what a name says about a colour --------------------------------------------------

def words(pattern):
    """Regex matching any of the |-separated words as whole parts of a kebab-case name."""
    return re.compile(r"(^|-)(" + pattern + r")(-|$)")


IGNORE = words(r"border|divider|outline|shadow|overlay|scrollbar|selection|backdrop|input|ring|placeholder|"
               r"disabled|hover|active|focus|pressed|gradient|code|syntax|alt\d*|transparent|caret|stroke|"
               r"tooltip|toast|badge|btn|button|chip|tag|snackbar|kbd")
TEXTISH = words(r"foreground|fg|text|txt|ink|font|content|heading|copy|typography")
MUTEDISH = words(r"muted|secondary|subtle|tertiary|dim|soft|weak|caption|hint|light")
SURFACEISH = words(r"card|surface|panel|paper|popover|elevated|raised|sheet|modal|dialog|menu|dropdown")
SURFACE2 = words(r"secondary|muted|base-200|container|tile|well")
BGISH = words(r"background|bg|canvas|page|body|base|base-100|app")
ACCENTS = [(words(r"primary|brand|accent|theme|main|key|highlight|logo"), 3.0),
           (words(r"secondary|tertiary|link|tint|cta|action|interactive|selected"), 2.0),
           (words(r"red|orange|amber|yellow|lime|green|emerald|teal|cyan|sky|blue|indigo|violet|"
                  r"purple|fuchsia|pink|rose|gold|coral|mint|navy|berry|plum|forest"), 1.5)]
# Alert colours fill out a palette but never lead it: a red "destructive" is not the brand.
STATUS = words(r"info|success|warning|warn|danger|error|destructive|positive|negative|notice|caution|critical")
MAIN_SHADE = re.compile(r"(^|-)(default|main|base|value|500|600)$")


def kebab(name):
    """"--primaryTxtColor", "colors.brand.500" -> "primary-txt", "brand-500"."""
    n = re.sub(r"([a-z0-9])([A-Z])", r"\1-\2", name.lstrip("-$@"))
    n = re.sub(r"[^a-z0-9]+", "-", n.lower()).strip("-")
    n = re.sub(r"^(colou?rs?|palette|theme|tw|clr|c)-", "", n)
    return re.sub(r"-colou?rs?$", "", n)


def role_of(name):
    """(role, weight) for a colour named `name`; role is bg, surface, text, muted, accent, status, any or None.
    (Browser-bar colours from manifests and <meta name="theme-color"> get the role "chrome".)"""
    n = kebab(name)
    if IGNORE.search(n):
        return None, 0
    shade = 1.0 if MAIN_SHADE.search(n) else 0.35 if re.search(r"(^|-)(\d{2,3}|light|lighter|dark|darker)$", n) else 1.0
    text = TEXTISH.search(n) or BGISH.search(n)
    after = n[text.end() - 1:] if text else ""
    if text and words(r"on").search(after):
        return None, 0  # "fg-on-accent": drawn on another colour
    if text and STATUS.search(n):
        return "status", 0.5  # "bg-error", "text-danger": an alert's colours, not the page's
    if text and words(r"accent|brand|highlight").search(after):
        return "accent", 2.0  # "fg-accent", "bg-accent": the accent itself ("bg-primary" is a background level)
    text = TEXTISH.search(n)
    if text:
        before = n[:text.start()]
        if any(p.search(before) for p, _ in ACCENTS) or STATUS.search(before):
            return None, 0  # "primary-foreground": the text drawn on the primary colour
        return ("muted" if MUTEDISH.search(n) else "text"), 3.0
    if SURFACEISH.search(n):
        return "surface", 3.0
    if SURFACE2.search(n) and (BGISH.search(n) or n in ("muted", "secondary")) and not ACCENTS[0][0].search(n):
        return "surface", 2.0
    if BGISH.search(n):
        return "bg", 3.0
    if words(r"on|contrast").search(n):
        return None, 0
    for pattern, weight in ACCENTS:
        if pattern.search(n):
            return "accent", weight * shade
    if STATUS.search(n):
        return "status", 1.0 * shade
    return "any", shade


# --- reading the repo ---------------------------------------------------------------


class Finds:
    def __init__(self):
        self.items = []  # (hex, role, weight, context, source)
        self.mode_hint = None
        self.css_vars = {}  # (context, name) -> value, page-wide variables from every stylesheet
        self.pending = []  # stylesheet colour declarations, resolved once every file is read

    def resolve_css(self):
        """Turn the stylesheet declarations into finds. Variables resolve within their own file
        first, then across the project (a palette in one file, its roles mapped in another)."""
        for ctx, name, value, scope, fixed, source, local in self.pending:
            if SHADE_FN.search(value):
                continue
            value = resolve(value, ctx, local, self.css_vars)
            if SHADE_FN.search(value):
                continue
            role, weight = (fixed, 1.0) if fixed else role_of(name)
            self.add(parse_color(value, bare_triplet=not fixed), role, weight * scope, ctx, source)
        self.pending = []

    def add(self, color, role, weight, context, source):
        if color and role and weight > 0:
            self.items.append((color, role, weight, context, source))


def context_of(selectors):
    """default, dark or light for a nest of selectors and @media wrappers (innermost decides).
    A selector list that names a mode and also the bare page (html[data-theme=light], :root)
    is the default; ':not(.dark)' names no mode."""
    ctx = "default"
    for sel in selectors:
        parts = [re.sub(r":not\([^()]*\)", "", p).strip() for p in sel.split(",")]
        marks = ["dark" if DARK_SELECTOR.search(p) else "light" if LIGHT_SELECTOR.search(p) else None for p in parts]
        marked = [m for m in marks if m]
        if marked and not any(PAGE_SELECTOR.match(parts[i]) for i, m in enumerate(marks) if not m):
            ctx = marked[0]
        elif marked:
            ctx = "default"
    return ctx


def css_declarations(text):
    """(selector stack, property, value) for every declaration, following nesting."""
    text = re.sub(r"/\*.*?\*/", " ", text, flags=re.S)
    text = re.sub(r"(?<![:\w'\"/])//[^\n]*", " ", text)  # Sass/Less line comments (not the // in a URL)
    text = re.sub(r"#\{([^{}]*)\}", r"\1", text)  # Sass interpolation: --x: #{$text} is $text
    stack, pos = [], 0
    for m in re.finditer(r"[{};]", text):
        chunk = text[pos:m.start()].strip()
        if m.group() == "{":
            stack.append(chunk)
        else:
            if ":" in chunk and (not chunk.startswith("@") or re.match(r"@[\w-]+\s*:", chunk)):  # Less @x: ...
                prop, value = chunk.split(":", 1)
                yield tuple(stack), prop.strip(), value.strip()
            if m.group() == "}" and stack:
                stack.pop()
        pos = m.end()


# :root, html, body or *, maybe with a class or attribute (html.dark, :root[data-theme=x]), and nothing inside
PAGE_SELECTOR = re.compile(r"^(:root|html|body|:host|\*)(\.[\w-]+|\[[^\]]*\]|:[\w-]+(\([^)]*\))?)*$")


def file_context(source):
    """A stylesheet under a dark or light folder or file name (themes/dark.scss) speaks for that mode."""
    for mode in ("dark", "light"):
        if re.search(r"(?i)(^|[/_.-])" + mode + r"([/_.-]|$)", source):
            return mode
    return "default"


def resolve(value, ctx, *tables):
    """Replace var(--x), $x and @x with page-wide values (a few levels deep), from the first
    table that has them: the same context first, then the default one."""
    for _ in range(8):
        m = REF.search(value)
        if not m:
            break
        name = m.group(1) or m.group(2)
        found = next((t[key] for key in ((ctx, name), ("default", name)) for t in tables if key in t), "")
        value = value[:m.start()] + found + value[m.end():]
    return value


def read_css(text, source, finds):
    page_vars, decls = {}, []  # (context, name) -> value set page-wide; every colour declaration in order
    # a file named for a mode speaks for it, unless its own selectors already say which block is which
    in_file = "default" if DARK_SELECTOR.search(text) or LIGHT_SELECTOR.search(text) else file_context(source)
    for stack, prop, value in css_declarations(text):
        ctx = context_of(stack)
        ctx = in_file if ctx == "default" else ctx
        value = re.sub(r"\s*!(default|global|important)\b", "", value).strip()
        if VARIABLE.match(prop):
            # page-wide variables (:root, html, body, @theme, a dark/light theme block, a Sass or Less
            # variable at the top of the file) speak for the whole UI; ones set inside a component's
            # own selector are local overrides
            # (@mixin, @layer and @media wrappers don't decide this: what they wrap does)
            sels = [sel for sel in stack if not re.match(r"@(mixin|layer|media|supports|include)\b", sel)]
            page = not sels or ctx != "default" or any(PAGE_SELECTOR.match(part.strip()) or part.startswith("@theme")
                                                        for sel in sels for part in sel.split(","))
            if page:
                if any(sel.startswith("@mixin") for sel in stack):  # alternative themes: the first is the default
                    page_vars.setdefault((ctx, prop), value)
                else:  # the cascade: a later page-wide value wins
                    page_vars[(ctx, prop)] = value
                finds.css_vars.setdefault((ctx, prop), value)
            scope = 1.0 if page else 0.3
            if value.startswith("(") and prop[0] == "$":  # a Sass map: $theme-colors: ("primary": $blue, ...)
                for key, item in re.findall(r"""['"]?([\w-]+)['"]?\s*:\s*([^,()]+(?:\([^()]*\))?)""", value[1:]):
                    decls.append((ctx, key, item.strip(), scope, None))
            else:
                decls.append((ctx, prop, value, scope, None))
        elif prop in ("background", "background-color", "color") and stack and any(
                PAGE_SELECTOR.match(re.sub(r":not\([^()]*\)", "", part).strip()) for part in stack[-1].split(",")):
            decls.append((ctx, prop, value, 2.0, "bg" if prop != "color" else "text"))
    finds.pending += [d + (source, page_vars) for d in decls]


def js_object_colors(text):
    """(key path, colour) for colour strings in JS/TS/JSON: object keys, arrays and constants."""
    text = re.sub(r"/\*.*?\*/|(?<![:'\"])//[^\n]*", " ", text, flags=re.S)
    stack = []
    token = re.compile(r"""(?:\b(?:const|let|var)\s+([\w$]+)\s*(?::[^=\n]*)?=|(['"]?)([\w$-]+)\2\s*:)\s*"""
                       r"""(?:([{\[])|(['"`])([^'"`\n]*)\5)|([{}\[\]])|(['"`])([^'"`\n]*)\8""")
    for m in token.finditer(text):
        key = m.group(1) or m.group(3)
        if m.group(7):
            if m.group(7) in "{[":
                stack.append(None)
            elif stack:
                stack.pop()
        elif m.group(4):
            stack.append(key)
        else:
            color = parse_color(m.group(6) if key else m.group(9), bare_triplet=bool(key))
            if color and (key or any(stack)):
                yield [k for k in stack if k] + ([key] if key else []), color


def name_from_path(path):
    """The meaningful name in a key path: skip shade and wrapper keys like 500, DEFAULT, value."""
    keys = [k for k in path if not re.fullmatch(r"(?i)(colors?|palette|theme|extend|tokens?|light|value|"
                                                     r"\$value|default|main|base|\d{2,3})", k)]
    tail = path[-1]
    name = "-".join(keys[-2:]) if keys else tail
    return name + ("" if keys and keys[-1] == tail else "-" + tail)


def read_theme_file(text, source, finds):
    hint = re.search(r"""\bmode\s*:\s*['"](dark|light)['"]""", text)
    if hint:
        finds.mode_hint = hint.group(1)
    for path, color in js_object_colors(text):
        ctx = "dark" if any(re.fullmatch(r"(?i)dark", k) for k in path[:-1]) else "default"
        role, weight = role_of(name_from_path(path)) if path else ("any", 1.0)
        finds.add(color, role, weight, ctx, source)


def read_manifest(text, source, finds):
    try:
        data = json.loads(text)
    except ValueError:
        return
    if isinstance(data, dict):
        pair = (str(data.get("theme_color", "")).lower(), str(data.get("background_color", "")).lower())
        if pair in STOCK_MANIFESTS:  # left as the project generator wrote it
            return
        finds.add(parse_color(str(data.get("theme_color", ""))), "chrome", 3.0, "default", source)
        finds.add(parse_color(str(data.get("background_color", ""))), "bg", 1.0, "default", source)


def read_markup(text, source, finds, counts):
    for m in re.finditer(r"""<meta[^>]+name=["']theme-color["'][^>]*>""", text, re.I):
        content = re.search(r"""content=["']([^"']+)""", m.group())
        if content:  # media="(prefers-color-scheme: dark)" makes it the dark mode's colour
            finds.add(parse_color(content.group(1)), "chrome", 3.0, context_of([m.group()]), source)
    for style in re.findall(r"<style[^>]*>(.*?)</style>", text, re.S | re.I):
        read_css(style, source, finds)
    tailwind_classes(text, counts)


def tailwind_classes(text, counts):
    """Count Tailwind palette classes (bg-indigo-600, in markup or @apply); dark: variants count less."""
    for m in TAILWIND_CLASS.finditer(text):
        if 400 <= int(m.group(2)) <= 800:
            c = TAILWIND_600[m.group(1)]
            counts[c] = counts.get(c, 0) + (0.15 if text[max(0, m.start() - 5):m.start()] == "dark:" else 0.4)


def scan(root, files):
    """Collect colour finds from the UI files in `files` (paths relative to root)."""
    finds, counts, weight_by_file = Finds(), {}, {}

    def text_of(rel):
        try:
            if os.path.getsize(os.path.join(root, rel)) > MAX_BYTES:
                return None
            with open(os.path.join(root, rel), encoding="utf-8", errors="replace") as f:
                return f.read()
        except OSError:
            return None

    ui = [f for f in files if not STOCK.search(f) and not EMAIL.search(f) and not NOT_PRODUCT & set(f.split("/")[:-1])
          and not re.search(r"\.(test|spec|stories|story)\.", f) and (
        os.path.splitext(f)[1].lower() in STYLE_EXTS | MARKUP_EXTS
        or THEME_FILE.match(f.split("/")[-1]) or MANIFEST_FILE.match(f.split("/")[-1])
        or LOGO_FILE.match(f.split("/")[-1]))]
    ui.sort(key=lambda f: (not THEME_FILE.match(f.split("/")[-1]), os.path.splitext(f)[1] not in STYLE_EXTS, f.count("/"), f))
    for rel in ui[:MAX_FILES]:
        text = text_of(rel)
        if not text:
            continue
        name, ext = rel.split("/")[-1], os.path.splitext(rel)[1].lower()
        before = sum(counts.values())
        if MANIFEST_FILE.match(name):
            read_manifest(text, rel, finds)
        elif THEME_FILE.match(name):
            read_theme_file(text, rel, finds)
        elif ext == ".svg":
            # each colour once, in the file's own order, so the result never depends on hashing
            logo = dict.fromkeys(parse_color(v) for v in re.findall(r"""(?:fill|stroke|stop-color)\s*[=:]\s*["']?([^"';>\s]+)""", text))
            for color in [c for c in logo if c]:
                finds.add(color, "accent", 1.5, "default", rel)
        elif ext in STYLE_EXTS:
            read_css(text, rel, finds)
            tailwind_classes(text, counts)
        else:
            read_markup(text, rel, finds, counts)
        if ext in STYLE_EXTS | MARKUP_EXTS:  # colours written straight into styles and components
            for m in HEX.finditer(text):
                if alpha_of(m.group()) >= 0.5 and not re.match(r"[\w-]", text[m.end():m.end() + 1] or " "):
                    c = to_hex(from_hex(m.group()))
                    counts[c] = counts.get(c, 0) + 0.5
        if sum(counts.values()) > before:
            weight_by_file[rel] = sum(counts.values()) - before
    finds.resolve_css()
    for color, n in counts.items():
        finds.add(color, "any", min(n, 3.0), "default", "")
    sources = sorted({item[4] for item in finds.items if item[4]})
    if not sources and counts:  # only repeated classes and hex values: name the files that use them most
        sources = sorted(sorted(weight_by_file, key=lambda f: (-weight_by_file[f], f))[:5])
    return finds, sources


# --- building the theme ---------------------------------------------------------------


def ranked(finds, role, contexts):
    """Colours of `role`, best first, preferring the listed contexts in order."""
    score = {}
    for color, r, w, ctx, _ in finds.items:
        if r == role and ctx in contexts:
            score[color] = score.get(color, 0) + w * (1.0 if ctx == contexts[0] else 0.6)
    return sorted(score, key=lambda c: -score[c])


def accents(finds, contexts):
    """Chromatic colours, best first: named accents count most, repeated hex values a little,
    alert colours (status) least. Shades of one hue are merged into the strongest."""
    score, lead = {}, set()
    for color, r, w, ctx, _ in finds.items:
        if r in ("accent", "chrome", "any", "status") and not is_neutral(color):
            factor = 1.0 if ctx == contexts[0] else 0.6 if ctx in contexts else 0.4
            score[color] = score.get(color, 0) + w * factor * (0.6 if r == "status" else 1.0)
            if r != "status":
                lead.add(color)
    groups = []
    for color in sorted(score, key=lambda c: -score[c]):
        for g in groups:
            if hue_gap(g[0], color) < 18:
                g[1] += score[color] * 0.5
                g[2] = g[2] or color in lead
                break
        else:
            groups.append([color, score[color], color in lead])
    groups.sort(key=lambda g: (not g[2], -g[1]))  # a colour that is not only an alert leads
    return [(c, s, can_lead) for c, s, can_lead in groups]


def readable(color, against, ratio, mode):
    """Move `color` toward white (dark mode) or black (light mode) until it meets `ratio` against all."""
    hue, light, sat = hls(color)
    for _ in range(60):
        if min(contrast(color, a) for a in against) >= ratio:
            return color
        light = clamp(light + (0.02 if mode == "dark" else -0.02))
        color = to_hex(colorsys.hls_to_rgb(hue, light, sat))
    return "#ffffff" if mode == "dark" else "#000000"


def backdrops(theme, glows=True):
    """What text may sit on: the gradient stops and panels, and (glows=True) the stops under
    each corner glow. Body text is checked with glows; accents, which are mostly lines,
    dots and labels away from the corners, without."""
    bgs = list(theme["background"]) + [theme["surface"]]
    for glow in theme.get("glow", []) if glows else []:
        bgs += [blend(b, glow) for b in theme["background"]]
    return bgs


def build(finds):
    """Theme dict from scan() finds, or None when the repo shows no UI colours."""
    base_bg = ranked(finds, "bg", ["default"]) or ranked(finds, "surface", ["default"])
    hint = finds.mode_hint
    if base_bg:
        mode = "dark" if luminance(from_hex(base_bg[0])) < 0.18 else "light"
    else:
        text = ranked(finds, "text", ["default"])
        # only light and dark variants: the one the UI defines more fully
        weight = {m: sum(w for _, r, w, ctx, _ in finds.items if r == "bg" and ctx == m) for m in ("dark", "light")}
        mode = hint or ("dark" if weight["dark"] and weight["dark"] >= weight["light"] else "light" if weight["light"]
                        else ("light" if luminance(from_hex(text[0])) < 0.18 else "dark") if text else None)
    contexts = ["default", mode, "dark" if mode == "light" else "light"] if base_bg else [mode, "default"]
    accent_list = accents(finds, contexts)
    named = [c for c, r, *_ in finds.items if r in ("bg", "surface", "text", "accent", "chrome")]
    if not accent_list and len(named) < 2:
        return None
    mode = mode or "light"  # nothing says: most UIs are light, and one with only dark: variants is
    if not base_bg:
        contexts = [mode, "default"]
    brand = accent_list[0][0] if accent_list and accent_list[0][2] else None
    hue = hls(brand)[0] if brand else hls(accent_list[0][0])[0] if accent_list else 0.7

    bg = (ranked(finds, "bg", contexts) or ranked(finds, "surface", contexts) or [None])[0]
    if not bg or (luminance(from_hex(bg)) < 0.18) != (mode == "dark"):
        bg = to_hex(colorsys.hls_to_rgb(hue, 0.11, 0.45) if mode == "dark" else colorsys.hls_to_rgb(hue, 0.97, 0.3))
    surface = next((c for c in ranked(finds, "surface", contexts) if c != bg and contrast(c, bg) < 1.5), None)
    surface = surface or (mix(bg, "#ffffff", 0.07) if mode == "dark" else mix(bg, "#ffffff", 0.7))
    # keep the backdrop far enough from the text colour's end of the scale (a mid-grey UI gets lighter/darker)
    room = "#ffffff" if mode == "dark" else "#000000"
    away = "light" if mode == "dark" else "dark"
    bg, surface = readable(bg, [room], 9, away), readable(surface, [room], 8, away)

    palette = [c for c, *_ in accent_list][:6]
    # by name: primary, brand, accent, ... (one that vanishes into the background, like a white
    # theme_color on a white page, is not an accent)
    named = [c for c in ranked(finds, "accent", contexts) if contrast(c, bg) >= 1.5]
    if not brand or (named and is_neutral(named[0]) and contrast(named[0], bg) >= 3):
        # a monochrome UI (say a near-black primary): its main colour leads, other hues follow
        neutral = [c for c in named if is_neutral(c) and contrast(c, bg) >= 3]
        palette = (neutral[:1] + palette)[:6]
    seed = palette[0] if palette else to_hex(colorsys.hls_to_rgb(hue, 0.5, 0.6))
    h0, l0, s0 = hls(seed)
    for step in (150, 40, -40, 200, 95, -95):  # too few UI hues: add related ones
        if len(palette) >= 4:
            break
        candidate = to_hex(colorsys.hls_to_rgb((h0 + step / 360) % 1, clamp(l0, 0.35, 0.6), max(s0, 0.55)))
        if all(hue_gap(candidate, p) >= 25 or is_neutral(p) for p in palette):
            palette.append(candidate)
    accent = palette[0]

    a2 = palette[1] if len(palette) > 1 else accent
    stops = [mix(bg, accent, 0.10), bg, mix(bg, a2, 0.10)] if mode == "dark" else \
        [mix(bg, accent, 0.05), bg, mix(bg, a2, 0.05)]
    texts = ranked(finds, "text", contexts) + ["#ffffff" if mode == "dark" else mix("#000000", accent, 0.08)]
    text = next(c for c in texts if (luminance(from_hex(c)) > 0.4) == (mode == "dark") or c == texts[-1])
    mutes = [c for c in ranked(finds, "muted", contexts) if contrast(c, bg) >= 3]
    # the corner glows: strongest first, dimmed until the text reads well over them too
    # (a very light accent glowing on a dark page can wash out even white text)
    for strength in ((0x4d, 0x40, 0x33, 0x26, 0x1a, 0x0d) if mode == "dark" else (0x1f, 0x14, 0x0d)):
        glow = [f"{accent}{strength:02x}", f"{a2}{strength * 5 // 6:02x}"]
        theme = {"mode": mode, "background": stops, "glow": glow, "surface": surface}
        under = backdrops(theme)
        theme["text"] = readable(text, under, TARGET["text"], mode)
        theme["muted"] = readable(mutes[0] if mutes else mix(theme["text"], bg, 0.3), under, TARGET["other"], mode)
        if min(contrast(theme["text"], b) for b in under) >= TARGET["text"]:
            break
    theme["palette"] = [readable(c, backdrops(theme, False), TARGET["other"], mode) for c in palette]
    theme["accent"] = theme["palette"][0]
    on = "#ffffff" if mode == "light" else mix(min(stops, key=lambda c: luminance(from_hex(c))), "#000000", 0.5)
    theme["onAccent"] = on
    # an accent dark/light enough for the backdrop but too close to onAccent: push it further
    theme["palette"] = [readable(c, [on], TARGET["other"], mode)
                        if contrast(c, on) < TARGET["other"] else c for c in theme["palette"]]
    theme["accent"] = theme["palette"][0]
    return theme


def problems(theme):
    """Readability problems in a theme (empty list = fine). Used by validate_storyboard.py."""
    out = []
    checks = [("text", theme["text"], MINIMUM["text"], True), ("muted", theme["muted"], MINIMUM["other"], True),
              ("accent", theme["accent"], MINIMUM["other"], False)]
    checks += [(f"palette[{i}]", c, MINIMUM["other"], False) for i, c in enumerate(theme["palette"])]
    for name, color, ratio, glows in checks:
        worst = min(contrast(color, b) for b in backdrops(theme, glows))
        if worst < ratio:
            out.append(f"{name} {color} has contrast {worst:.1f}:1 against the background, needs {ratio:g}:1")
    for name, color in [("accent", theme["accent"])] + [(f"palette[{i}]", c) for i, c in enumerate(theme["palette"])]:
        if contrast(theme["onAccent"], color) < MINIMUM["other"]:
            out.append(f"onAccent {theme['onAccent']} is hard to read on {name} {color}")
    return out


def repo_theme(root, files):
    """{"sources": [...], "video": theme} for analyze_repo.py, or None without UI colours."""
    finds, sources = scan(root, files)
    theme = build(finds)
    return {"sources": sources[:12], "video": theme} if theme else None


def main():
    if len(sys.argv) != 2 or not os.path.isdir(sys.argv[1]):
        print(__doc__.strip().splitlines()[2].strip(), file=sys.stderr)
        return 2
    root = os.path.abspath(sys.argv[1])
    files = []
    for dirpath, dirnames, names in os.walk(root):
        dirnames[:] = [d for d in dirnames if not d.startswith(".") and d not in ("node_modules", "dist", "build", "vendor")]
        files += [os.path.relpath(os.path.join(dirpath, n), root).replace(os.sep, "/") for n in names]
    print(json.dumps(repo_theme(root, files), indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
