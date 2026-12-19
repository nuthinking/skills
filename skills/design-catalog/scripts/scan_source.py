#!/usr/bin/env python3
"""design-catalog: scan an app's source for its stack, routes, components and every design value.

Usage:
    python3 scan_source.py [app-root] [--out .design-catalog/scan.json] [--md] [--quiet]

Writes a JSON inventory (default .design-catalog/scan.json under the app root) and, with --md,
prints a Markdown summary for reading. Standard library only; runs from any directory.

What it finds
- project: framework, versions, styling systems, UI/icon libraries, fonts, package manager,
  Tailwind version and config, shadcn, Storybook, AGENTS.md / CLAUDE.md / DESIGN.md, workspaces
- routes: file-based routes (Next app/pages, Remix/React Router, Astro, SvelteKit, Nuxt) and
  paths found in router config
- components: exported PascalCase components, where they live, how often they are used, likely kind
- tailwind: every utility of interest with counts and files, classified (color, spacing, sizing,
  radius, shadow, font_size, font_weight, font_family, leading, tracking, border, ring, opacity,
  z, motion) and variants used (hover, dark, breakpoints)
- css: colours, lengths, radii, shadows, font families, durations from stylesheets, <style> blocks,
  styled-components/emotion templates and @apply; custom properties declared and used
- inline_styles: style={{ }} and style="" occurrences with their values
- drift_signals: grey palette families mixed, arbitrary values, off-grid spacing, duplicate
  component kinds, raw palette use next to defined tokens, dark mode presence
- component_left_alone: inputs that are bare on purpose (inside a group component, or drawing no box)
- component_candidates: primitives (button, icon-button, input, dialog, card, badge, ...) that screens rebuild
  instead of using a component: CSS component classes (@layer components / @apply) with their uses
  and hand-copied look-alikes, the same class string repeated across files, and headless primitives
  (Radix, Headless UI, Base UI, Ark) assembled by hand in several files. Found from source alone, so
  states that are never on screen when measuring (a closed dialog) are still found.
- component_library: the shared primitive components that already exist (Button, Input, Dialog...)
"""

from __future__ import annotations

import argparse
import json
import math
import os
import re
import sys
from collections import Counter, defaultdict

SKIP_DIRS = {
    "node_modules", ".git", ".next", "dist", "build", "out", ".turbo", ".cache", "coverage", ".vercel",
    ".design-catalog", "storybook-static", ".svelte-kit", ".nuxt", ".astro", "vendor", "__pycache__",
    ".output", "target", ".parcel-cache", ".expo", "ios", "android", "public", ".storybook",
}
CODE_EXT = {".tsx", ".jsx", ".ts", ".js", ".mjs", ".cjs", ".vue", ".svelte", ".astro", ".html", ".mdx"}
STYLE_EXT = {".css", ".scss", ".sass", ".less"}
ALL_EXT = CODE_EXT | STYLE_EXT

PALETTE_FAMILIES = {
    "slate", "gray", "zinc", "neutral", "stone", "red", "orange", "amber", "yellow", "lime", "green",
    "emerald", "teal", "cyan", "sky", "blue", "indigo", "violet", "purple", "fuchsia", "pink", "rose",
    "mauve", "mist", "olive", "taupe",
}
GREY_FAMILIES = {"slate", "gray", "zinc", "neutral", "stone", "mauve", "mist", "olive", "taupe"}
SHADES = {"50", "100", "200", "300", "400", "500", "600", "700", "800", "900", "950"}
TEXT_SIZES = {"xs", "sm", "base", "lg", "xl", "2xl", "3xl", "4xl", "5xl", "6xl", "7xl", "8xl", "9xl"}
TEXT_NON_COLOR = TEXT_SIZES | {"left", "center", "right", "justify", "start", "end", "wrap", "nowrap", "balance", "pretty", "ellipsis", "clip"}
BORDER_NON_COLOR = {"0", "2", "4", "8", "solid", "dashed", "dotted", "double", "hidden", "none", "collapse", "separate", "spacing"}
SHADOW_SIZES = {"2xs", "xs", "sm", "md", "lg", "xl", "2xl", "none", "inner"}
RING_NON_COLOR = {"0", "1", "2", "4", "8", "inset"}
OUTLINE_NON_COLOR = {"none", "hidden", "0", "1", "2", "4", "8", "dashed", "dotted", "double", "solid"}
BG_NON_COLOR = {"none", "cover", "contain", "auto", "fixed", "local", "scroll", "repeat", "no-repeat", "repeat-x", "repeat-y", "repeat-round", "repeat-space", "center", "top", "bottom", "left", "right", "clip-border", "clip-padding", "clip-content", "clip-text", "origin-border", "origin-padding", "origin-content", "blend-normal"}
WEIGHTS = {"thin", "extralight", "light", "normal", "medium", "semibold", "bold", "extrabold", "black"}
COLOR_PREFIXES = ("bg", "text", "border", "border-x", "border-y", "border-t", "border-r", "border-b", "border-l", "border-s", "border-e", "ring", "ring-offset", "outline", "fill", "stroke", "from", "via", "to", "decoration", "accent", "caret", "divide", "placeholder", "shadow", "inset-ring", "inset-shadow")
SPACING_PREFIXES = ("p", "px", "py", "pt", "pr", "pb", "pl", "ps", "pe", "m", "mx", "my", "mt", "mr", "mb", "ml", "ms", "me", "gap", "gap-x", "gap-y", "space-x", "space-y", "inset", "inset-x", "inset-y", "top", "right", "bottom", "left", "start", "end", "indent", "scroll-m", "scroll-p")
SIZING_PREFIXES = ("w", "h", "size", "min-w", "max-w", "min-h", "max-h", "basis")
COLOR_FUNC_RE = re.compile(r"(#[0-9a-fA-F]{3,8}\b|\b(?:rgba?|hsla?|oklch|oklab|lab|lch|color)\([^)]*\))")
LENGTH_RE = re.compile(r"(?<![\w.-])(-?\d*\.?\d+)(px|rem|em)\b")
DURATION_RE = re.compile(r"(?<![\w.-])(\d*\.?\d+)(ms|s)\b")
STRING_RE = re.compile(r"\"((?:[^\"\\\n]|\\.)*)\"|'((?:[^'\\\n]|\\.)*)'|`((?:[^`\\]|\\.)*)`", re.S)
CLASS_TOKEN_RE = re.compile(r"^!?-?[a-z][a-z0-9]*(?:-[a-z0-9.%/]+|-\[[^\]]+\]|-\([^)]+\))*(?:/[0-9a-z.\[\]]+)?$")
COMPONENT_DIR_RE = re.compile(r"(^|/)(components?|ui|design-system|primitives|elements|atoms|molecules|organisms|shared|common|lib/ui)(/|$)")
KIND_RE = [
    ("button", re.compile(r"Button|Btn|CTA$", re.I)), ("input", re.compile(r"^(Text)?Input$|TextField|^Field$", re.I)),
    ("textarea", re.compile(r"Textarea|TextArea", re.I)), ("select", re.compile(r"Select|Combobox|Dropdown(?!Menu)", re.I)),
    ("checkbox", re.compile(r"Checkbox", re.I)), ("radio", re.compile(r"Radio", re.I)), ("switch", re.compile(r"Switch|Toggle", re.I)),
    ("menu", re.compile(r"Menu", re.I)), ("dialog", re.compile(r"Dialog|Modal|Sheet|Drawer", re.I)), ("popover", re.compile(r"Popover", re.I)),
    ("tooltip", re.compile(r"Tooltip", re.I)), ("card", re.compile(r"Card|Panel|Tile", re.I)), ("badge", re.compile(r"Badge|Pill|Chip|Tag$", re.I)),
    ("tabs", re.compile(r"Tabs?$", re.I)), ("nav", re.compile(r"Nav|Sidebar|Header|TopBar|AppBar|Breadcrumb", re.I)), ("table", re.compile(r"Table|DataGrid", re.I)),
    ("list", re.compile(r"List$|ListItem", re.I)), ("avatar", re.compile(r"Avatar", re.I)), ("alert", re.compile(r"Alert|Banner|Callout|Notice", re.I)),
    ("toast", re.compile(r"Toast|Snackbar|Notification", re.I)), ("spinner", re.compile(r"Spinner|Loader|Loading", re.I)),
    ("empty", re.compile(r"Empty", re.I)), ("skeleton", re.compile(r"Skeleton", re.I)), ("form", re.compile(r"Form|Label|Fieldset", re.I)),
    ("layout", re.compile(r"Layout|Container|Section|Stack|Grid|Page(Wrapper|Shell)?$|Footer", re.I)), ("heading", re.compile(r"Heading|Title|^H[1-6]$", re.I)),
    ("progress", re.compile(r"Progress|Meter", re.I)), ("link", re.compile(r"Link", re.I)), ("icon", re.compile(r"Icon", re.I)),
]


def rel(root: str, path: str) -> str:
    return os.path.relpath(path, root).replace(os.sep, "/")


def walk(root: str):
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS and not d.startswith(".") or d in (".storybook",)]
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        for f in filenames:
            ext = os.path.splitext(f)[1].lower()
            if ext in ALL_EXT and not f.endswith(".d.ts") and not f.endswith(".min.js"):
                yield os.path.join(dirpath, f)


def read(path: str) -> str:
    try:
        with open(path, encoding="utf-8", errors="replace") as fh:
            return fh.read()
    except OSError:
        return ""


def strip_comments(text: str, css: bool = False) -> str:
    text = re.sub(r"/\*.*?\*/", lambda m: "\n" * m.group(0).count("\n"), text, flags=re.S)
    if not css:
        text = re.sub(r"(?m)(^|[^:\\\"'`])//[^\n]*", lambda m: m.group(1), text)
    return text


def line_of(text: str, pos: int) -> int:
    return text.count("\n", 0, pos) + 1


# ---------------------------------------------------------------- project facts

def load_json(path: str):
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return None


def detect_project(root: str, files: list[str]) -> dict:
    pkg = load_json(os.path.join(root, "package.json")) or {}
    deps = {}
    for key in ("dependencies", "devDependencies", "peerDependencies"):
        deps.update(pkg.get(key) or {})
    workspaces = pkg.get("workspaces")
    if isinstance(workspaces, dict):
        workspaces = workspaces.get("packages")
    pnpm_ws = os.path.exists(os.path.join(root, "pnpm-workspace.yaml"))
    ws_packages = []
    patterns = list(workspaces or [])
    if pnpm_ws:
        for line in read(os.path.join(root, "pnpm-workspace.yaml")).splitlines():
            m = re.match(r"\s*-\s*['\"]?([^'\"#]+)", line)
            if m:
                patterns.append(m.group(1).strip())
    for pat in patterns:
        base = pat.split("*")[0].rstrip("/")
        d = os.path.join(root, base)
        if pat.endswith("*") and os.path.isdir(d):
            for sub in sorted(os.listdir(d)):
                if os.path.exists(os.path.join(d, sub, "package.json")):
                    ws_packages.append(f"{base}/{sub}")
        elif os.path.exists(os.path.join(root, pat, "package.json")):
            ws_packages.append(pat)

    def has(*names):
        return next((n for n in names if n in deps), None)

    def ver(name):
        v = deps.get(name)
        return re.sub(r"^[\^~>=<\s]*", "", v) if isinstance(v, str) else None

    framework = None
    for name, label in (("next", "next"), ("@remix-run/react", "remix"), ("react-router", "react-router"), ("gatsby", "gatsby"), ("astro", "astro"), ("@tanstack/react-start", "tanstack-start"), ("@sveltejs/kit", "sveltekit"), ("nuxt", "nuxt"), ("vue", "vue"), ("svelte", "svelte"), ("expo", "expo"), ("react-native", "react-native"), ("vite", "vite")):
        if name in deps:
            framework = label
            break
    if framework == "react-router" and "react-router-dom" in deps and "vite" in deps:
        framework = "vite+react-router"
    if framework is None and "react-scripts" in deps:
        framework = "create-react-app"
    if framework is None and "react" in deps:
        framework = "react"

    styling = []
    if "tailwindcss" in deps or "@tailwindcss/vite" in deps or "@tailwindcss/postcss" in deps:
        styling.append("tailwind")
    if has("styled-components"):
        styling.append("styled-components")
    if has("@emotion/react", "@emotion/styled"):
        styling.append("emotion")
    if has("@vanilla-extract/css"):
        styling.append("vanilla-extract")
    if has("sass", "sass-embedded", "node-sass"):
        styling.append("sass")
    if has("less"):
        styling.append("less")
    if has("@stitches/react"):
        styling.append("stitches")
    if has("@pandacss/dev"):
        styling.append("panda")
    if any(".module.css" in f or ".module.scss" in f for f in files):
        styling.append("css-modules")
    if not styling or (styling == ["css-modules"]):
        if any(f.endswith(".css") for f in files):
            styling.append("css")

    ui_libs = [n for n in deps if re.match(r"^(@radix-ui/|radix-ui$|@base-ui|react-aria|@react-aria|react-aria-components|@headlessui/|@mantine/|@mui/|@chakra-ui/|antd$|@ant-design/|@nextui-org/|@heroui/|@shadcn|@ark-ui/|@kobalte/|bits-ui|vaul|cmdk|sonner|react-hot-toast|@tremor/|flowbite|daisyui|@park-ui|primereact|@fluentui/|@blueprintjs/)", n)]
    icon_libs = [n for n in deps if re.match(r"^(lucide-react|lucide|@heroicons/|@tabler/icons|react-icons|@phosphor-icons/|@radix-ui/react-icons|@iconify/|@fortawesome/|iconoir-react|@remixicon/)", n)]
    helpers = [n for n in deps if n in ("class-variance-authority", "clsx", "classnames", "tailwind-merge", "tailwind-variants", "cva")]
    motion = [n for n in deps if n in ("framer-motion", "motion", "@react-spring/web", "gsap", "auto-animate", "@formkit/auto-animate")]
    fonts = [n for n in deps if n.startswith("@fontsource") or n in ("geist", "@vercel/geist", "next/font")]

    tailwind_version = None
    tw = ver("tailwindcss")
    if tw:
        tailwind_version = tw.split(".")[0] if tw[0].isdigit() else tw
    tailwind_config = [rel(root, os.path.join(root, f)) for f in os.listdir(root) if re.match(r"tailwind\.config\.(js|cjs|mjs|ts)$", f)] if os.path.isdir(root) else []

    pm = "npm"
    for lock, name in (("pnpm-lock.yaml", "pnpm"), ("yarn.lock", "yarn"), ("bun.lock", "bun"), ("bun.lockb", "bun"), ("package-lock.json", "npm")):
        if os.path.exists(os.path.join(root, lock)):
            pm = name
            break
    if isinstance(pkg.get("packageManager"), str):
        pm = pkg["packageManager"].split("@")[0]

    shadcn = load_json(os.path.join(root, "components.json"))
    src_dir = "src" if os.path.isdir(os.path.join(root, "src")) else "."
    storybook = os.path.isdir(os.path.join(root, ".storybook")) or any(n.startswith("@storybook/") or n == "storybook" for n in deps)
    scripts = pkg.get("scripts") or {}

    return {
        "name": pkg.get("name"),
        "framework": framework,
        "framework_version": ver({"next": "next", "vite+react-router": "vite", "vite": "vite", "remix": "@remix-run/react", "react-router": "react-router", "astro": "astro", "gatsby": "gatsby", "sveltekit": "@sveltejs/kit", "nuxt": "nuxt", "vue": "vue", "svelte": "svelte", "expo": "expo", "react-native": "react-native", "tanstack-start": "@tanstack/react-start", "create-react-app": "react-scripts", "react": "react"}.get(framework or "", "")),
        "react": ver("react"),
        # what components can be written in; None for a plain HTML/CSS site, where CSS classes are the components
        "component_framework": next((label for name, label in (("react", "react"), ("preact", "preact"), ("vue", "vue"), ("nuxt", "vue"), ("svelte", "svelte"), ("@sveltejs/kit", "svelte"), ("solid-js", "solid"), ("@angular/core", "angular"), ("lit", "lit"), ("astro", "astro")) if name in deps), None),
        "typescript": "typescript" in deps or os.path.exists(os.path.join(root, "tsconfig.json")),
        "styling": styling,
        "tailwind_version": tailwind_version,
        "tailwind_config": tailwind_config,
        "shadcn": {"present": shadcn is not None, "style": (shadcn or {}).get("style"), "css": (shadcn or {}).get("tailwind", {}).get("css"), "base_color": (shadcn or {}).get("tailwind", {}).get("baseColor"), "css_variables": (shadcn or {}).get("tailwind", {}).get("cssVariables"), "aliases": (shadcn or {}).get("aliases")} if shadcn is not None else {"present": False},
        "ui_libraries": sorted(ui_libs),
        "icon_libraries": sorted(icon_libs),
        "class_helpers": sorted(helpers),
        "motion_libraries": sorted(motion),
        "font_packages": sorted(fonts),
        "storybook": storybook,
        "testing": sorted(n for n in deps if n in ("vitest", "jest", "@playwright/test", "playwright", "cypress", "@testing-library/react")),
        "browser_drivers": sorted(n for n in deps if n in ("playwright", "playwright-core", "@playwright/test", "puppeteer", "puppeteer-core")),
        "package_manager": pm,
        "scripts": {k: scripts[k] for k in ("dev", "build", "start", "lint", "typecheck", "test", "check") if k in scripts},
        "src_dir": src_dir,
        "workspaces": ws_packages,
        "docs": {k: os.path.exists(os.path.join(root, k)) for k in ("AGENTS.md", "CLAUDE.md", "DESIGN.md", "README.md", "product/README.md", ".cursorrules", ".github/copilot-instructions.md")},
        "git": os.path.isdir(os.path.join(root, ".git")),
    }


# ---------------------------------------------------------------- routes

def detect_routes(root: str, files: list[str], project: dict) -> list[dict]:
    routes = []
    seen = set()

    def add(path, file, kind):
        key = (path, file)
        if key in seen:
            return
        seen.add(key)
        routes.append({"path": path, "file": file, "kind": kind})

    for f in files:
        r = rel(root, f)
        m = re.match(r"(?:src/)?app/(.*?)(?:/)?(page|layout|loading|error|not-found)\.(tsx|jsx|js|mdx)$", r)
        if m and project.get("framework") in ("next", None, "react"):
            if m.group(2) != "page":
                continue
            segs = [s for s in m.group(1).split("/") if s and not (s.startswith("(") and s.endswith(")")) and not s.startswith("@")]
            path = "/" + "/".join(re.sub(r"^\[\.\.\.(.+)\]$", r"*\1", re.sub(r"^\[\[?(.+?)\]?\]$", r":\1", s)) for s in segs)
            add(path.replace("//", "/"), r, "next-app")
            continue
        m = re.match(r"(?:src/)?pages/(.*)\.(tsx|jsx|js|mdx|vue|astro)$", r)
        if m and not m.group(1).startswith("api/") and not m.group(1).split("/")[-1].startswith("_"):
            segs = m.group(1).split("/")
            if segs[-1] == "index":
                segs = segs[:-1]
            path = "/" + "/".join(re.sub(r"^\[\.\.\.(.+)\]$", r"*\1", re.sub(r"^\[(.+)\]$", r":\1", s)) for s in segs)
            kind = "astro-pages" if r.endswith(".astro") else "nuxt-pages" if r.endswith(".vue") else "next-pages"
            add(path, r, kind)
            continue
        m = re.match(r"app/routes/(.*)\.(tsx|jsx|js|mdx)$", r)
        if m:
            name = m.group(1)
            if name.startswith("_") and "." not in name:
                continue
            path = "/" + re.sub(r"\$(\w+)", r":\1", name.replace("._index", "").replace("_index", "").replace(".", "/"))
            add(path.rstrip("/") or "/", r, "remix")
            continue
        m = re.match(r"src/routes/(.*?)(?:/)?\+page\.svelte$", r)
        if m:
            path = "/" + re.sub(r"\[(\w+)\]", r":\1", m.group(1))
            add(path.rstrip("/") or "/", r, "sveltekit")
            continue
    # router config paths (react-router / vue-router / tanstack)
    for f in files:
        if not f.endswith((".tsx", ".jsx", ".ts", ".js")):
            continue
        text = read(f)
        if "createBrowserRouter" in text or "<Route" in text or "createRouter(" in text or "createFileRoute" in text:
            for m in re.finditer(r"path\s*[:=]\s*[\"'`]([^\"'`]+)[\"'`]", text):
                add(m.group(1), rel(root, f), "router-config")
            for m in re.finditer(r"createFileRoute\([\"'`]([^\"'`]+)[\"'`]\)", text):
                add(m.group(1), rel(root, f), "tanstack-router")
    routes.sort(key=lambda r: (r["path"].count("/"), r["path"]))
    return routes


# ---------------------------------------------------------------- tailwind classes

def split_variants(token: str) -> tuple[list[str], str]:
    parts, depth, cur = [], 0, ""
    for ch in token:
        if ch in "[(":
            depth += 1
        elif ch in "])":
            depth -= 1
        if ch == ":" and depth == 0:
            parts.append(cur)
            cur = ""
        else:
            cur += ch
    parts.append(cur)
    return parts[:-1], parts[-1]


def classify_color_value(prefix: str, val: str) -> tuple[str, str] | None:
    """Return (category, kind) for a value after a colour-capable prefix, or None if not ours."""
    base = val.split("/")[0]
    if base.startswith("[") and base.endswith("]"):
        inner = base[1:-1]
        if re.match(r"^(#|rgb|hsl|oklch|oklab|lab|lch|color\(|var\(|--)", inner):
            return ("color", "arbitrary")
        if prefix == "shadow" or prefix == "inset-shadow":
            return ("shadow", "arbitrary")
        if prefix == "text":
            return ("font_size", "arbitrary")
        if prefix in ("border", "border-x", "border-y", "border-t", "border-r", "border-b", "border-l", "border-s", "border-e", "divide", "ring", "outline", "decoration", "stroke"):
            return ("border", "arbitrary")
        return None
    if base.startswith("(") and base.endswith(")"):
        return ("color", "token")
    fam_shade = re.match(r"^([a-z]+)-(\d{2,3})$", base)
    if fam_shade and fam_shade.group(1) in PALETTE_FAMILIES and fam_shade.group(2) in SHADES:
        return ("color", "palette")
    if base in ("white", "black", "transparent", "current", "inherit"):
        return ("color", "named")
    if prefix == "text":
        if base in TEXT_NON_COLOR:
            return ("font_size", "scale") if base in TEXT_SIZES else None
        return ("color", "token")
    if prefix in ("border", "border-x", "border-y", "border-t", "border-r", "border-b", "border-l", "border-s", "border-e", "divide"):
        if base in BORDER_NON_COLOR:
            return ("border", "scale") if base[0].isdigit() else None
        return ("color", "token")
    if prefix in ("shadow", "inset-shadow"):
        if base in SHADOW_SIZES:
            return ("shadow", "scale")
        return ("color", "token")
    if prefix in ("ring", "inset-ring", "ring-offset"):
        if base in RING_NON_COLOR:
            return ("ring", "scale")
        return ("color", "token")
    if prefix == "outline":
        if base in OUTLINE_NON_COLOR:
            return ("ring", "scale") if base[0].isdigit() else None
        return ("color", "token")
    if prefix == "bg":
        if base in BG_NON_COLOR or base.startswith(("gradient-", "linear-", "radial", "conic", "size-", "position-", "clip-", "origin-", "blend-")):
            return None
        if "-" in base and base.split("-")[0] in ("left", "right", "top", "bottom", "center"):
            return None
        return ("color", "token")
    if prefix in ("from", "via", "to"):
        if re.match(r"^\d+%$", base):
            return None
        return ("color", "token")
    if prefix in ("fill", "stroke"):
        if base == "none" or base.isdigit():
            return None
        return ("color", "token")
    if prefix == "decoration":
        if base.isdigit() or base in ("solid", "double", "dotted", "dashed", "wavy", "auto", "from-font"):
            return None
        return ("color", "token")
    if prefix in ("accent", "caret", "placeholder"):
        return ("color", "token")
    return None


def classify_token(token: str) -> dict | None:
    """Classify a Tailwind utility. Returns {category, kind, prefix, value, variants} or None."""
    variants, base = split_variants(token)
    base = base.lstrip("!")
    neg = base.startswith("-")
    if neg:
        base = base[1:]
    if not CLASS_TOKEN_RE.match(base) and not re.match(r"^[a-z][a-z0-9-]*$", base):
        return None
    m = re.match(r"^border(?:-([xytrblse]))?(?:-(0|2|4|8|\[\d[^\]]*\]|\(--[^)]+\)))?$", base)
    if m:
        val = m.group(2) or "DEFAULT"
        return {"category": "border", "kind": "arbitrary" if val.startswith("[") else "token" if val.startswith("(") else "scale", "prefix": "border" + ("-" + m.group(1) if m.group(1) else ""), "value": val, "variants": variants}
    # longest prefix first
    for prefix in sorted(COLOR_PREFIXES, key=len, reverse=True):
        if base.startswith(prefix + "-"):
            val = base[len(prefix) + 1 :]
            res = classify_color_value(prefix, val)
            if res:
                return {"category": res[0], "kind": res[1], "prefix": prefix, "value": val, "variants": variants}
            if prefix in ("text", "bg", "border", "shadow", "ring", "outline", "from", "via", "to", "fill", "stroke", "decoration", "divide", "accent", "caret", "placeholder", "border-x", "border-y", "border-t", "border-r", "border-b", "border-l", "border-s", "border-e", "ring-offset", "inset-ring", "inset-shadow"):
                break
    if base in ("shadow", "ring", "border", "outline", "inset-ring", "inset-shadow"):
        return {"category": {"shadow": "shadow", "inset-shadow": "shadow", "ring": "ring", "inset-ring": "ring", "border": "border", "outline": "ring"}[base], "kind": "scale", "prefix": base, "value": "DEFAULT", "variants": variants}
    m = re.match(r"^rounded(?:-(t|r|b|l|tl|tr|br|bl|s|e|ss|se|es|ee))?(?:-(.+))?$", base)
    if m:
        val = m.group(2) or "DEFAULT"
        kind = "arbitrary" if val.startswith("[") else "token" if val.startswith("(") else "scale"
        return {"category": "radius", "kind": kind, "prefix": "rounded" + ("-" + m.group(1) if m.group(1) else ""), "value": val, "variants": variants}
    for prefix in sorted(SPACING_PREFIXES, key=len, reverse=True):
        if base.startswith(prefix + "-"):
            val = base[len(prefix) + 1 :]
            if val in ("auto", "px", "full", "reverse") or re.match(r"^\d+(\.\d+)?$", val) or re.match(r"^\d+/\d+$", val) or val.startswith("[") or val.startswith("("):
                kind = "arbitrary" if val.startswith("[") else "token" if val.startswith("(") else "px" if val == "px" else "auto" if val in ("auto", "reverse") else "fraction" if "/" in val else "scale"
                return {"category": "spacing", "kind": kind, "prefix": prefix, "value": ("-" if neg else "") + val, "variants": variants}
            break
    for prefix in sorted(SIZING_PREFIXES, key=len, reverse=True):
        if base.startswith(prefix + "-"):
            val = base[len(prefix) + 1 :]
            if re.match(r"^\d+(\.\d+)?$", val) or re.match(r"^\d+/\d+$", val) or val.startswith("[") or val.startswith("(") or val in ("px", "full", "screen", "fit", "min", "max", "auto", "dvh", "svh", "lvh", "dvw", "svw", "lvw", "prose", "none") or val in TEXT_SIZES:
                kind = "arbitrary" if val.startswith("[") else "token" if val.startswith("(") else "scale"
                return {"category": "sizing", "kind": kind, "prefix": prefix, "value": val, "variants": variants}
            break
    m = re.match(r"^font-(.+)$", base)
    if m:
        val = m.group(1)
        if val in WEIGHTS or re.match(r"^\[\d+\]$", val):
            return {"category": "font_weight", "kind": "arbitrary" if val.startswith("[") else "scale", "prefix": "font", "value": val, "variants": variants}
        if val.startswith("(") or val.startswith("[") or val in ("sans", "serif", "mono") or re.match(r"^[a-z][a-z0-9-]*$", val) and not val.startswith(("stretch", "feature", "variant", "optical", "synthesis")):
            return {"category": "font_family", "kind": "arbitrary" if val.startswith("[") else "scale" if val in ("sans", "serif", "mono") else "token", "prefix": "font", "value": val, "variants": variants}
    m = re.match(r"^leading-(.+)$", base)
    if m:
        return {"category": "leading", "kind": "arbitrary" if m.group(1).startswith("[") else "scale", "prefix": "leading", "value": m.group(1), "variants": variants}
    m = re.match(r"^tracking-(.+)$", base)
    if m:
        return {"category": "tracking", "kind": "arbitrary" if m.group(1).startswith("[") else "scale", "prefix": "tracking", "value": m.group(1), "variants": variants}
    m = re.match(r"^opacity-(.+)$", base)
    if m:
        return {"category": "opacity", "kind": "scale", "prefix": "opacity", "value": m.group(1), "variants": variants}
    m = re.match(r"^z-(.+)$", base)
    if m:
        return {"category": "z", "kind": "arbitrary" if m.group(1).startswith("[") else "scale", "prefix": "z", "value": m.group(1), "variants": variants}
    m = re.match(r"^(duration|ease|delay|animate|transition)(?:-(.+))?$", base)
    if m:
        return {"category": "motion", "kind": "arbitrary" if (m.group(2) or "").startswith("[") else "scale", "prefix": m.group(1), "value": m.group(2) or "DEFAULT", "variants": variants}
    return None


def extract_strings(text: str) -> list[tuple[str, int]]:
    out = []
    for m in STRING_RE.finditer(text):
        s = m.group(1) if m.group(1) is not None else m.group(2) if m.group(2) is not None else m.group(3)
        if s is None:
            continue
        if m.group(3) is not None:
            s = re.sub(r"\$\{[^}]*\}", " ", s)
        out.append((s, line_of(text, m.start())))
    return out


def scan_tailwind(text: str, is_markup: bool) -> list[tuple[dict, str, int]]:
    """Yield (classification, token, line) for every utility in the file's strings."""
    results = []
    candidates: list[tuple[str, int]] = []
    if is_markup:
        for m in re.finditer(r"\bclass(?:Name)?\s*=\s*(\"[^\"]*\"|'[^']*'|\{[^}]*\})", text):
            candidates.append((m.group(1).strip("\"'{}"), line_of(text, m.start())))
        for m in re.finditer(r"class:list=\{([^}]*)\}", text):
            candidates.append((m.group(1), line_of(text, m.start())))
        for m in re.finditer(r"@apply\s+([^;]+);", text):
            candidates.append((m.group(1), line_of(text, m.start())))
    candidates.extend(extract_strings(text))
    for m in re.finditer(r"@apply\s+([^;]+);", text):
        candidates.append((m.group(1), line_of(text, m.start())))
    for s, line in candidates:
        if len(s) > 4000:
            continue
        for tok in s.split():
            if "://" in tok or tok.startswith(("http", "/", "./", "../", "@/")):
                continue
            c = classify_token(tok)
            if c:
                results.append((c, tok, line))
    return results


# ---------------------------------------------------------------- css values

CSS_COLOR_PROPS = {"color", "background", "background-color", "border-color", "border-top-color", "border-right-color", "border-bottom-color", "border-left-color", "outline-color", "fill", "stroke", "caret-color", "accent-color", "text-decoration-color", "border", "border-top", "border-right", "border-bottom", "border-left", "box-shadow", "outline", "text-shadow", "background-image"}
CSS_SPACING_PROPS = {"padding", "padding-top", "padding-right", "padding-bottom", "padding-left", "padding-inline", "padding-block", "margin", "margin-top", "margin-right", "margin-bottom", "margin-left", "margin-inline", "margin-block", "gap", "row-gap", "column-gap", "inset", "top", "right", "bottom", "left"}
CSS_RADIUS_PROPS = {"border-radius", "border-top-left-radius", "border-top-right-radius", "border-bottom-right-radius", "border-bottom-left-radius"}
CSS_SIZING_PROPS = {"width", "height", "min-width", "max-width", "min-height", "max-height"}


def scan_css_text(text: str, where: str) -> dict:
    """Extract design values from CSS-like text. where: 'stylesheet' | 'style-block' | 'css-in-js' | 'inline'."""
    found = {"colors": [], "spacing": [], "radius": [], "font_size": [], "line_height": [], "letter_spacing": [], "border_width": [], "shadow": [], "font_family": [], "duration": [], "sizing": [], "custom_props": [], "var_uses": [], "font_weight": []}
    clean = strip_comments(text, css=True)
    for m in re.finditer(r"(?<![\w-])((?:--)?[a-zA-Z][\w-]*)\s*:\s*([^;{}]+?)\s*(?=;|\}|$)", clean, flags=re.M):
        prop, val, line = m.group(1).lower(), m.group(2).strip(), line_of(clean, m.start())
        if not val or val.startswith("{"):
            continue
        if prop.startswith("--"):
            found["custom_props"].append((prop, val, line))
            for c in COLOR_FUNC_RE.findall(val):
                found["colors"].append((c, line, prop))
            continue
        for v in re.findall(r"var\((--[\w-]+)", val):
            found["var_uses"].append((v, line, prop))
        if prop in CSS_COLOR_PROPS:
            for c in COLOR_FUNC_RE.findall(val):
                found["colors"].append((c, line, prop))
            if re.search(r"\b(white|black)\b", val):
                for c in re.findall(r"\b(white|black)\b", val):
                    found["colors"].append((c, line, prop))
        if prop in ("box-shadow", "text-shadow") and not val.startswith("var("):
            found["shadow"].append((val, line))
        if prop in CSS_SPACING_PROPS:
            for n, u in LENGTH_RE.findall(val):
                found["spacing"].append((n + u, line, prop))
        if prop in CSS_RADIUS_PROPS:
            for n, u in LENGTH_RE.findall(val):
                found["radius"].append((n + u, line, prop))
            if "%" in val:
                found["radius"].append((val, line, prop))
        if prop == "font-size":
            for n, u in LENGTH_RE.findall(val):
                found["font_size"].append((n + u, line))
        if prop == "line-height":
            found["line_height"].append((val, line))
        if prop == "letter-spacing":
            found["letter_spacing"].append((val, line))
        if prop == "font-weight":
            found["font_weight"].append((val, line))
        if prop in ("border", "border-width", "border-top", "border-bottom", "border-left", "border-right", "outline-width", "outline"):
            for n, u in LENGTH_RE.findall(val):
                found["border_width"].append((n + u, line))
        if prop == "font-family" or prop == "font":
            fam = val.split(",")[0].strip().strip("\"'") if prop == "font-family" else None
            if fam and not fam.startswith("var("):
                found["font_family"].append((fam, line))
        if prop in ("transition", "transition-duration", "animation", "animation-duration"):
            for n, u in DURATION_RE.findall(val):
                found["duration"].append((n + u, line))
        if prop in CSS_SIZING_PROPS:
            for n, u in LENGTH_RE.findall(val):
                found["sizing"].append((n + u, line, prop))
    return found


def scan_inline_styles(text: str, path: str) -> list[dict]:
    out = []
    for m in re.finditer(r"style\s*=\s*\{\{(.*?)\}\}", text, flags=re.S):
        body = m.group(1)
        if len(body) > 600:
            body = body[:600]
        out.append({"file": path, "line": line_of(text, m.start()), "snippet": re.sub(r"\s+", " ", body.strip())[:160], "values": re.findall(r"(?:#[0-9a-fA-F]{3,8}\b|\b(?:rgba?|hsla?|oklch)\([^)]*\)|\b\d+(?:\.\d+)?(?:px|rem|em)\b|(?<=:\s)\d+(?=\s*[,}]))", body)})
    for m in re.finditer(r"\sstyle\s*=\s*\"([^\"]{3,})\"", text):
        out.append({"file": path, "line": line_of(text, m.start()), "snippet": m.group(1)[:160], "values": re.findall(r"(?:#[0-9a-fA-F]{3,8}\b|\b(?:rgba?|hsla?|oklch)\([^)]*\)|\b\d+(?:\.\d+)?(?:px|rem|em)\b)", m.group(1))})
    return out


# ---------------------------------------------------------------- components

def find_components(root: str, files: list[str]) -> list[dict]:
    comps: dict[tuple[str, str], dict] = {}
    code_files = [f for f in files if f.endswith((".tsx", ".jsx", ".ts", ".js", ".vue", ".svelte", ".astro"))]
    texts = {f: read(f) for f in code_files}
    for f, text in texts.items():
        r = rel(root, f)
        names = set()
        if f.endswith((".vue", ".svelte", ".astro")):
            name = os.path.splitext(os.path.basename(f))[0]
            if name[0].isupper() or f.endswith(".vue"):
                names.add(name[0].upper() + name[1:])
        else:
            clean = strip_comments(text)
            for m in re.finditer(r"export\s+(?:default\s+)?(?:async\s+)?function\s+([A-Z][A-Za-z0-9_]*)", clean):
                names.add(m.group(1))
            for m in re.finditer(r"export\s+(?:default\s+)?(?:const|let)\s+([A-Z][A-Za-z0-9_]*)\s*(?::[^=]+)?=", clean):
                names.add(m.group(1))
            for m in re.finditer(r"export\s*\{([^}]*)\}", clean):
                for part in m.group(1).split(","):
                    nm = part.strip().split(" as ")[-1].strip()
                    if re.match(r"^[A-Z][A-Za-z0-9_]*$", nm):
                        names.add(nm)
            for m in re.finditer(r"export\s+default\s+([A-Z][A-Za-z0-9_]*)\s*;?", clean):
                names.add(m.group(1))
            if not names:
                continue
            # keep only names that look like components (JSX in file or React import)
            if "<" not in clean or not re.search(r"</?[A-Za-z]", clean):
                if "React" not in clean and "forwardRef" not in clean:
                    continue
        in_component_dir = bool(COMPONENT_DIR_RE.search(os.path.dirname(r) + "/"))
        for n in names:
            if n in ("Page", "Layout", "Loading", "Error", "NotFound", "Head", "App", "Document", "RootLayout", "Providers", "Template", "Default", "Metadata") and not in_component_dir:
                continue
            if re.match(r"(?:src/)?app/(?:.*/)?(page|layout|loading|error|not-found|template|default)\.(tsx|jsx)$", r) or re.match(r"(?:src/)?pages/", r):
                continue
            kind = next((k for k, rx in KIND_RE if rx.search(n)), None)
            comps[(n, r)] = {"name": n, "file": r, "kind": kind, "in_component_dir": in_component_dir, "uses_cva": "cva(" in text or "tv(" in text, "forward_ref": "forwardRef" in text, "as_child": "asChild" in text, "usages": 0, "used_in": [], "variants": sorted(set(re.findall(r"variant\s*:\s*\{([^}]*)\}", text)))[:1]}
    # usage counts
    for (n, r), comp in comps.items():
        tag = re.compile(r"<" + re.escape(n) + r"(?![A-Za-z0-9_.])")
        for f, text in texts.items():
            fr = rel(root, f)
            if fr == r:
                continue
            cnt = len(tag.findall(text))
            if cnt:
                comp["usages"] += cnt
                comp["used_in"].append(fr)
        comp["used_in"] = sorted(comp["used_in"])
        if comp["variants"]:
            comp["variants"] = sorted(set(re.findall(r"(?:^|[{,\n])\s*([a-z][A-Za-z0-9]*)\s*:", comp["variants"][0])))
    out = sorted(comps.values(), key=lambda c: (-c["usages"], c["file"]))
    return out


# ---------------------------------------------------------------- component candidates

# Working labels for the kinds of element the scan can tell apart, and the names an existing component of that
# kind may have. A label is only a handle for the report: when the app has its own component the candidate
# takes that name, and what a new component is called is settled with the owner, never here.
PRIMITIVE_NAMES = {"button": "Button", "icon-button": "IconButton", "input": "Input", "textarea": "Textarea", "select": "Select", "card": "Card", "badge": "Badge", "dialog": "Dialog"}
EXISTING_NAMES = {"button": {"Button"}, "icon-button": {"IconButton"}, "input": {"Input", "Field", "TextField", "TextInput"}, "textarea": {"Textarea", "TextArea"}, "select": {"Select"}, "card": {"Card"}, "badge": {"Badge", "Chip", "Pill", "Tag"}, "dialog": {"Dialog", "Modal"}}
CLASS_KIND = [
    ("button", re.compile(r"^(btn|button|cta)(?:-|$)")),
    ("textarea", re.compile(r"^textarea(?:-|$)")),
    ("select", re.compile(r"^select(?:-|$)")),
    ("input", re.compile(r"^(field|input|text-?field|form-(?:control|input))(?:-|$)")),
    ("dialog", re.compile(r"^(dialog|modal)(?:-|$)")),
    ("card", re.compile(r"^(card|panel|tile)(?:-|$)")),
    ("badge", re.compile(r"^(badge|chip|pill|tag)(?:-|$)")),
]
SIZE_WORDS = {"xs", "sm", "md", "lg", "xl", "small", "large", "icon", "tiny", "big"}
# where an element sits, not what it looks like: ignored when comparing two class strings
PLACEMENT_RE = re.compile(r"^-?(?:m[trblxyse]?|space-[xy]|self|justify-self|place-self|order|col-span|row-span|col-start|row-start|col-end|row-end|shrink|grow|flex-1|flex-auto|flex-none|flex-initial|basis|w|min-w|max-w|invisible|hidden|block|inline-block)(?:-|$)")
HEADLESS_SKIP = {"Slot", "Slottable", "VisuallyHidden", "Portal", "AccessibleIcon", "Direction", "DirectionProvider", "Primitive", "Form", "Label", "Separator", "AspectRatio", "Transition", "TransitionChild", "Fragment", "Field", "Fieldset", "Legend", "Description", "Button", "Input", "Textarea", "CloseButton", "DataInteractive"}
HUI_PRIMITIVES = {"Dialog", "Popover", "Listbox", "Menu", "Combobox", "Disclosure", "TabGroup", "Switch", "RadioGroup"}
CLASS_ATTR_RE = re.compile(r"\b(?:className|class)\s*=\s*(\"[^\"]*\"|'[^']*'|\{)")


def tag_before(text: str, pos: int) -> str | None:
    """The JSX/HTML tag whose attributes contain pos."""
    found = None
    for m in re.finditer(r"<([A-Za-z][\w.]*)", text[max(0, pos - 3000):pos]):
        found = m.group(1)
    return found


def class_strings(text: str) -> list[tuple[str, int, str | None, int]]:
    """Every class attribute: (joined class string, line, tag, offset). Expressions (cn(), clsx(), template
    literals, conditionals) contribute all their string literals."""
    out = []
    for m in CLASS_ATTR_RE.finditer(text):
        g = m.group(1)
        if g != "{":
            s = g[1:-1]
        else:
            depth, i = 1, m.end()
            while i < len(text) and depth and i - m.end() < 2000:
                if text[i] == "{":
                    depth += 1
                elif text[i] == "}":
                    depth -= 1
                i += 1
            s = " ".join(x for x, _ in extract_strings(text[m.end():i - 1]))
        s = re.sub(r"\s+", " ", s).strip()
        if s:
            out.append((s, line_of(text, m.start()), tag_before(text, m.start()), m.start()))
    return out


def visual_set(tokens) -> frozenset:
    """Class tokens that decide the look, without placement (margins, flex-item, width) utilities."""
    out = set()
    for t in tokens:
        base = split_variants(t)[1].lstrip("!")
        if PLACEMENT_RE.match(base):
            continue
        out.add(t)
    return frozenset(out)


def class_kind(name: str) -> str | None:
    return next((k for k, rx in CLASS_KIND if rx.match(name)), None)


VARIANT_WORDS = {"default", "primary", "secondary", "tertiary", "ghost", "outline", "outlined", "link", "text", "danger", "destructive", "warning", "success", "info", "neutral", "quiet", "subtle", "soft", "solid", "muted", "light", "dark", "accent", "brand", "plain", "inverse", "contrast", "minimal", "bordered", "flat", "elevated", "filled", "tonal", "pill", "round", "rounded", "square", "block", "wide", "full"}
PART_WORDS = {"header", "head", "title", "subtitle", "body", "footer", "content", "group", "label", "icon", "backdrop", "overlay", "item", "list", "wrapper", "wrap", "inner", "container", "description", "desc", "actions", "action", "close", "hint", "help", "media", "image", "img", "caption", "row", "col", "section", "divider", "addon", "prefix", "suffix", "dialog", "panel", "window"}


def variant_of(name: str, base_visual: frozenset | None = None, visual: frozenset | None = None) -> tuple[str, str | None]:
    """What a class is to its primitive. `.btn` -> ("variant", "default"); `.btn-quiet` -> ("variant", "quiet");
    `.btn-sm` -> ("size", "sm"); `.card-header` -> ("part", "header"). An unknown suffix is a variant when it
    restyles most of what the base class styles, otherwise a part (`.field-note`)."""
    rest = [p for p in name.split("-")[1:] if p] if class_kind(name) else []
    if not rest:
        return "variant", "default"
    word = "-".join(rest)
    if len(rest) == 1 and rest[0] in SIZE_WORDS:
        return "size", rest[0]
    if rest[-1] in PART_WORDS:
        return "part", word
    if all(r in VARIANT_WORDS for r in rest):
        return "variant", word
    if base_visual and visual is not None:
        bases = lambda vs: {re.sub(r"-[^-]+$", "", split_variants(t)[1]) for t in vs}  # noqa: E731  same property, any value
        b, v = bases(base_visual), bases(visual)
        if b and len(b & v) / len(b) >= 0.5:
            return "variant", word
    return "part", word


NOT_TEXT_INPUTS = re.compile(r"\btype\s*=\s*\{?[\"'](?:checkbox|radio|range|file|color|hidden|submit|button|image|reset)[\"']")


def kind_from_markup(tag: str | None, toks: frozenset, attrs: str = "") -> str | None:
    """Guess which primitive a class string styles, from its tag and utilities. None for layout."""
    if not tag:
        return None
    low = tag.lower()
    bases = {split_variants(t)[1] for t in toks}
    has = lambda *prefixes: any(b == p or b.startswith(p + "-") for b in bases for p in prefixes)  # noqa: E731
    padded = has("px", "py", "p", "size", "h")
    boxed = has("rounded") and (has("bg") or has("border"))
    if low in ("input", "textarea", "select"):
        # a styled control, not an invisible one laid over something else (a colour or file picker)
        if bases & {"opacity-0", "sr-only", "hidden", "invisible"} or not (has("border", "bg", "rounded") or has("px", "py", "p")):
            return None
        if low == "input" and NOT_TEXT_INPUTS.search(attrs):
            return None  # a checkbox, radio or slider is not a text field that bypasses the field component
        return low
    if low == "button" and padded and (has("rounded") or has("bg") or has("border")):
        # an icon-only button is its own primitive: nothing about it copies the labelled Button
        return "icon-button" if icon_only(toks, attrs) else "button"
    if (low == "a" or tag.endswith("Link")) and padded and boxed:
        return "button"
    if low == "span" and has("rounded") and has("bg") and has("px") and (has("text-xs") or "text-xs" in bases or "text-sm" in bases):
        return "badge"
    if low in ("div", "section", "article", "li", "aside") and boxed and has("p", "px", "py") and (has("border") or has("shadow")):
        return "card"
    return None


def tag_end(text: str, start: int) -> int:
    """Index just past the `>` that ends the tag opening at start. Braces and quotes are skipped, so the `>`
    of an arrow function or a comparison inside an attribute does not end it."""
    depth, quote, i, stop = 0, None, start, min(len(text), start + 4000)
    while i < stop:
        ch = text[i]
        if quote:
            if ch == quote and text[i - 1] != "\\":
                quote = None
        elif ch in "\"'`":
            quote = ch
        elif ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
        elif ch == ">" and depth <= 0:
            return i + 1
        i += 1
    return stop


def open_tag(text: str, off: int) -> str:
    """The whole opening tag whose attributes contain off: `<div aria-hidden className="…">`."""
    start = text.rfind("<", 0, off)
    return text[start:tag_end(text, start)] if start >= 0 else ""


def enclosing_component(text: str, off: int, names) -> str | None:
    """The innermost of the named components whose children contain off, or None."""
    best = None
    for name in names:
        opens = []
        for m in re.finditer(r"<(/?)" + re.escape(name) + r"(?![\w.])", text[:off]):
            if m.group(1):
                if opens:
                    opens.pop()
            elif not text[m.start():tag_end(text, m.start())].endswith("/>"):
                opens.append(m.start())
        if opens and (best is None or opens[-1] > best[0]):
            best = (opens[-1], name)
    return best[1] if best else None


BREAKPOINTS = {"sm", "md", "lg", "xl", "2xl", "3xl"}
# a component that draws the box round an input it is given: the input inside is meant to be bare
INPUT_GROUP_RE = re.compile(r"^(?:Input|Field|Form|Control|Search|Combobox|Command|Autocomplete)\w*(?:Group|Wrapper|Wrap|Box|Shell|Addon|Control|Item|Row|Input)$")
CONTAINER_TAGS = {"div", "section", "article", "li", "aside"}
LEFT_OUT = {
    "bar": "fixed or sticky: a bar or overlay, not a card",
    "decorative": "decorative (aria-hidden or no pointer events): part of an illustration",
    "overlay": "positioned over the page (absolute): a menu, popover or illustration piece",
    "frame": "no padding: a frame around media, an illustration, a list or a table",
    "row": "control-sized (fixed height or tight padding): a row or inline box",
    "section": "spans the page: a layout section",
    "nested": "inside a frame or decoration: a piece of an illustration",
    "one-off": "one of a kind: stays as written",
}


def resting(tokens) -> list[dict]:
    """Classified utilities that apply at rest: no hover, focus, dark or group variants (breakpoints are fine)."""
    out = []
    for t in tokens:
        c = classify_token(t)
        if c and not (set(c["variants"]) - BREAKPOINTS):
            out.append(c)
    return out


def scale_number(value: str) -> float | None:
    """Tailwind scale value as a number: `6`, `2.5`, `[18px]` (in units of 4px). None for names and tokens."""
    m = re.fullmatch(r"\[(\d*\.?\d+)(px|rem)\]", value)
    if m:
        return float(m.group(1)) * (4 if m.group(2) == "rem" else 0.25)
    return float(value) if re.fullmatch(r"\d*\.?\d+", value) else None


def component_paints(text: str, name: str) -> bool:
    """Whether the component called name, defined in text, draws a box itself: a fill, border or ring among
    the classes it writes. shadcn's FormControl (a Slot) and FormItem (spacing only) do not, so an input
    inside them is not excused by them."""
    m = re.search(r"\b(?:function|const|let)\s+" + re.escape(name) + r"\b", text)
    body = text
    if m:
        nxt = re.search(r"\n(?:export\s+)?(?:default\s+)?(?:async\s+)?(?:function|const|let)\s+[A-Z]", text[m.end():])
        body = text[m.start():m.end() + nxt.start()] if nxt else text[m.start():]
    for lit, _ in extract_strings(body):
        for c in resting(lit.split()):
            if c["prefix"] == "bg" and c["category"] == "color" and c["value"] not in ("transparent", "none", "inherit"):
                return True
            if c["prefix"] in ("border", "ring") and c["value"] not in ("0", "none", "transparent"):
                return True
    return False


def bare_input(toks) -> bool:
    """An input that draws no box of its own: transparent or no fill, no border, ring, shadow or radius. The box
    belongs to whatever wraps it (a prefix + input group)."""
    for c in resting(toks):
        if c["prefix"] == "bg" and c["value"] not in ("transparent", "none", "inherit"):
            return False
        if c["category"] in ("border", "ring", "radius", "shadow") and c["value"] not in ("0", "none"):
            return False
        if c["prefix"] in ("border", "shadow", "ring") and c["category"] == "color" and c["value"] not in ("transparent", "none"):
            return False
    return True


def icon_only(toks, attrs: str = "") -> bool:
    """A button that holds an icon or one character, not a label: a square of fixed size with no horizontal
    padding, or one named by `aria-label` with the same small padding on every side (`p-1.5`)."""
    cs = resting(toks)
    pads = {c["prefix"]: c["value"] for c in cs if c["category"] == "spacing" and re.fullmatch(r"p[xytrblse]?", c["prefix"]) and not c["variants"]}
    if "aria-label" in attrs and set(pads) == {"p"} and (scale_number(pads["p"]) or 99) <= 3:
        return True
    size = {}
    for c in resting(toks):
        if c["category"] == "sizing" and c["prefix"] in ("size", "w", "h") and scale_number(c["value"]) is not None and not c["variants"]:
            size[c["prefix"]] = c["value"]
        if c["category"] == "spacing" and c["prefix"] in ("px", "pl", "pr", "ps", "pe") and (scale_number(c["value"]) or 0) > 0:
            return False
    side = size.get("size") or (size.get("w") if size.get("w") == size.get("h") else None)
    return side is not None and (scale_number(side) or 99) <= 16


def paint_classes(toks) -> str:
    """The classes that paint an element, as written, in a fixed order (fill, border, shadow) so two
    spellings of one look group together: `bg-panel`, `border border-line`, `bg-bg shadow-raised`."""
    paint = []
    for part in ("bg", "border", "shadow"):
        for t in toks:
            c = classify_token(t)
            if not c or c["variants"] or t in paint:
                continue
            is_fill = c["prefix"] == "bg" and c["category"] == "color" and c["value"] not in ("transparent", "none", "inherit")
            is_border = c["prefix"] in ("border", "ring") and c["value"] not in ("0", "transparent", "none")
            is_shadow = c["prefix"] == "shadow" and c["value"] not in ("none", "0")
            if (part == "bg" and is_fill) or (part == "border" and is_border) or (part == "shadow" and is_shadow):
                paint.append(t)
    return " ".join(paint)


def container_look(tag: str | None, toks, attrs: str = "") -> dict | None:
    """A rounded container that paints something (fill, border or shadow): the paint classes it is written
    with, exactly as the code has them (`bg-panel`, `border border-line`, `bg-bg shadow-raised`), or why it is
    probably not a card at all. None for anything else. Nothing is named or classified here: the app's own
    classes are the looks. The left-out reason is a guess, for the agent to confirm."""
    if not tag or tag.lower() not in CONTAINER_TAGS:
        return None
    cs = resting(toks)
    bases = {split_variants(t)[1].lstrip("!") for t in toks if not (set(split_variants(t)[0]) - BREAKPOINTS)}
    radii = [c["value"] for c in cs if c["category"] == "radius" and c["prefix"] == "rounded" and c["value"] not in ("none", "0")]
    if not radii or "full" in radii:
        return None  # square, or a pill or avatar
    fill = [c["value"] for c in cs if c["category"] == "color" and c["prefix"] == "bg" and c["value"] not in ("transparent", "none", "inherit")]
    border = any(c["category"] in ("border", "ring") and c["prefix"] in ("border", "ring") and c["value"] != "0" for c in cs)
    shadow = any(c["prefix"] == "shadow" and c["value"] not in ("none", "0") for c in cs)
    if not (fill or border or shadow):
        return None
    pads = sorted(f"{c['prefix']}-{c['value']}" for c in cs if c["category"] == "spacing" and re.fullmatch(r"p[xytrblse]?", c["prefix"]) and not c["variants"] and c["value"] != "0")
    pad_max = max((scale_number(p.split("-", 1)[1]) or 4 for p in pads), default=0)
    fixed_h = [scale_number(c["value"]) for c in cs if c["category"] == "sizing" and c["prefix"] in ("h", "size") and not c["variants"]]
    out = None
    if bases & {"fixed", "sticky"}:
        out = "bar"
    elif re.search(r"aria-hidden(?!\s*=\s*\{?\s*[\"']?false)", attrs) or "pointer-events-none" in bases:
        out = "decorative"
    elif "absolute" in bases:
        out = "overlay"
    elif not pads:
        out = "frame"
    elif pad_max < 3 or any(h is not None and h <= 16 for h in fixed_h):
        out = "row"
    return {"paint": paint_classes(toks), "left_out": out, "padding": " ".join(pads), "radius": " ".join(f"rounded-{r}" if r != "DEFAULT" else "rounded" for r in dict.fromkeys(radii))}


API_PROPERTIES = (
    ("fill", lambda c: c["prefix"] == "bg" and c["category"] == "color"),
    ("text colour", lambda c: c["prefix"] == "text" and c["category"] == "color"),
    ("border", lambda c: c["prefix"] in ("border", "ring", "outline", "divide") or c["category"] in ("border", "ring")),
    ("shadow", lambda c: c["prefix"] == "shadow"),
    ("radius", lambda c: c["category"] == "radius"),
    ("padding", lambda c: c["category"] == "spacing" and re.fullmatch(r"p[xytrblse]?", c["prefix"])),
    ("size", lambda c: c["category"] == "sizing"),
    ("type", lambda c: c["category"] in ("font_size", "font_weight", "font_family", "leading", "tracking")),
)


def api_evidence(items: list[dict]) -> dict:
    """What the uses of one repeated element have in common and where they differ, read from their classes:
    the raw material for a component's API. `constant` is what every use writes for a property; `varies`
    lists, per property, the values written and how often. It reports; it does not decide. Whether a
    property that varies becomes a prop, stays at the call site or is drift to merge is for the agent and
    the owner, and so are the prop names."""
    uses = []
    for i in items:
        d = defaultdict(list)
        for t in i["classes"].split():
            c = classify_token(t)
            if not c or c["variants"]:
                continue  # the resting look at the base breakpoint; states and breakpoints follow their property
            prop = next((name for name, test in API_PROPERTIES if test(c)), None)
            if prop and t not in d[prop]:
                d[prop].append(t)
        uses.append({k: " ".join(sorted(v)) for k, v in d.items()})
    constant, varies = {}, []
    for name, _ in API_PROPERTIES:
        vals = Counter(u.get(name, "") for u in uses)
        if len(vals) == 1:
            if "" not in vals:
                constant[name] = next(iter(vals))
        else:
            varies.append({"property": name, "values": [[v or "none", n] for v, n in vals.most_common()]})
    return {"uses": len(items), "constant": constant, "varies": varies}


def api_line(api: dict) -> str:
    """`constant: radius rounded-full; varies: fill (bg-panel ×3, none ×1), padding (4 values, none repeats)`."""
    bits = []
    if api["constant"]:
        bits.append("the same in every use: " + ", ".join(f"{k} `{v}`" for k, v in api["constant"].items()))
    for v in api["varies"]:
        vals = v["values"]
        shown = ", ".join(f"`{x}` ×{n}" if x != "none" else f"none ×{n}" for x, n in vals[:4]) + (f", … {len(vals) - 4} more" if len(vals) > 4 else "")
        bits.append(f"{v['property']} varies ({shown})")
    return "; ".join(bits)


def styled_element(tag: str | None, toks, vis: frozenset) -> bool:
    """A plain HTML element with a look of its own: at least three classes about paint or type rather than
    layout (a form label is `text-sm font-medium text-zinc-700`). What it is does not matter; only that it is styled."""
    if not tag or not tag[0].islower() or tag.lower() in ("html", "body", "main", "svg", "path", "img", "video", "canvas", "iframe") or len(vis) < 3:
        return False
    look = [c for c in resting(toks) if c["category"] in ("color", "radius", "border", "ring", "shadow", "font_size", "font_weight", "font_family", "tracking")]
    return len(look) >= 3


def css_rules(text: str) -> list[dict]:
    """Every rule block, nested ones included: {selector, body (its own declarations, nested blocks removed),
    start, ancestors (selectors of the enclosing blocks)}."""
    rules, stack, boundary = [], [], 0
    for i, ch in enumerate(text):
        if ch == "{":
            sel = text[boundary:i].strip()
            stack.append({"selector": sel, "start": i + 1, "sel_pos": boundary + (len(text[boundary:i]) - len(text[boundary:i].lstrip())), "own": [], "own_from": i + 1})
            boundary = i + 1
        elif ch == "}":
            if not stack:
                boundary = i + 1
                continue
            r = stack.pop()
            r["own"].append(text[r["own_from"]:i])
            if stack:  # the parent's own declarations resume after this block
                stack[-1]["own"].append(text[stack[-1]["own_from"]:r["sel_pos"]])
                stack[-1]["own_from"] = i + 1
            rules.append({"selector": r["selector"], "body": " ".join(r["own"]), "start": r["sel_pos"], "ancestors": [x["selector"] for x in stack]})
            boundary = i + 1
        elif ch == ";":
            boundary = i + 1
    return rules


def css_component_classes(text: str, path: str) -> list[dict]:
    """Single-class rules that define a primitive: anything in @layer components, anything built with
    @apply, and plain CSS rules named like one (.btn, .card, .badge). Nested rules (`&:focus { }`) are read
    as part of their parent, not instead of it."""
    clean = strip_comments(text, css=True)
    out = []
    for r in css_rules(clean):
        sm = re.fullmatch(r"\.([A-Za-z][\w-]*)", r["selector"])
        if not sm:
            continue
        name, body = sm.group(1), r["body"]
        utilities = [t for a in re.findall(r"@apply\s+([^;]+);?", body) for t in a.split() if t != "!important"]
        in_layer = any(re.match(r"@layer\s+components\b", x) for x in r["ancestors"])
        kind = class_kind(name)
        if not utilities and not in_layer and not (kind and body.count(":") >= 2):
            continue
        out.append({"class": name, "file": path, "line": line_of(clean, r["start"]), "utilities": utilities, "in_layer": in_layer, "kind": kind})
    return out


def headless_usage(text: str) -> dict[str, dict]:
    """Headless primitives assembled in this file: {primitive: {"parts": {part: [class strings]}, "locals": set}}."""
    ns: dict[str, str] = {}
    for m in re.finditer(r"import\s*\{([^}]*)\}\s*from\s*[\"'](?:radix-ui|@base-ui(?:-components)?/react(?:/[\w-]+)?|@ark-ui/react(?:/[\w-]+)?)[\"']", text):
        for part in m.group(1).split(","):
            bits = [b.strip() for b in part.strip().split(" as ")]
            if bits[0] and bits[0][0].isupper() and bits[0] not in HEADLESS_SKIP:
                ns[bits[-1]] = bits[0]
    for m in re.finditer(r"import\s+\*\s+as\s+(\w+)\s+from\s*[\"']@radix-ui/react-([\w-]+)[\"']", text):
        prim = "".join(p.capitalize() for p in m.group(2).split("-"))
        if prim not in HEADLESS_SKIP and prim not in ("Icons",):
            ns[m.group(1)] = prim
    found: dict[str, dict] = {}

    def add(prim, part, pos, local):
        seg = text[pos:pos + 1200]
        cut = seg.find("<")
        seg = seg if cut < 0 else seg[:cut]
        cm = re.search(r"\bclassName\s*=\s*(\"[^\"]*\"|'[^']*'|\{`[^`]*`\}|\{\"[^\"]*\"\})", seg)
        cls = re.sub(r"\s+", " ", cm.group(1).strip("{}`\"'")).strip() if cm else ""
        f = found.setdefault(prim, {"parts": {}, "locals": set()})
        f["parts"].setdefault(part, []).append(cls)
        f["locals"].add(local)

    for local, prim in ns.items():
        for m in re.finditer(r"<" + re.escape(local) + r"\.([A-Z]\w*)", text):
            add(prim, m.group(1), m.end(), local)
    for m in re.finditer(r"import\s*\{([^}]*)\}\s*from\s*[\"']@headlessui/react[\"']", text):
        names = [b.strip().split(" as ")[-1].strip() for b in m.group(1).split(",") if b.strip()]
        for prim in HUI_PRIMITIVES & set(names):
            for n in names:
                if n == prim or n.startswith(prim):
                    part = n[len(prim):] or "Root"
                    for t in re.finditer(r"<" + re.escape(n) + r"(?![\w.])", text):
                        add(prim, part, t.end(), n)
            for t in re.finditer(r"<" + re.escape(prim) + r"\.([A-Z]\w*)", text):
                add(prim, t.group(1), t.end(), prim)
    return found


def is_toggle(text: str, off: int) -> bool:
    """A selectable chip, tab or switch: pressed/selected state in its attributes, or a class attribute that picks
    between two looks (`on ? "bg-text text-bg" : "bg-panel"`)."""
    start = text.rfind("<", 0, off)
    start = start if start >= 0 else max(0, off - 600)
    seg = text[start:off + 600]
    end = re.search(r"(?<!=)>", seg[off - start:])  # the end of the tag, not an arrow function's =>
    seg = seg[:off - start + (end.start() if end else len(seg))]
    if re.search(r"aria-(?:pressed|selected|checked)\b|role\s*=\s*[\"'](?:tab|switch|option|radio|checkbox|menuitemradio|menuitemcheckbox)[\"']", seg):
        return True
    cm = re.search(r"\bclass(?:Name)?\s*=\s*\{(.{0,600})", text[off:off + 700], flags=re.S)
    return bool(cm and re.search(r"\?\s*[\"'`][^\"'`]*\b(?:bg|border)-[^\"'`]*[\"'`]\s*:\s*[\"'`][^\"'`]*\b(?:bg|border)-", cm.group(1)))


def find_component_candidates(root: str, files: list[str], components: list[dict], project: dict) -> tuple[list[dict], list[dict], list[dict]]:
    """Primitives screens rebuild instead of using a component, and the primitive components that exist.
    Empty on a site with no component framework (plain HTML/CSS): there the CSS class is the component."""
    if not project.get("component_framework"):
        return [], [], []

    def skip(path):
        return "design-catalog" in path or re.search(r"\.(test|spec|stories)\.", path)

    code = {rel(root, f): read(f) for f in files if os.path.splitext(f)[1].lower() in CODE_EXT and not skip(rel(root, f))}
    css_classes = []
    for f in files:
        r = rel(root, f)
        if skip(r):
            continue
        if os.path.splitext(f)[1].lower() in STYLE_EXT:
            css_classes.extend(css_component_classes(read(f), r))
    for r, text in code.items():
        for m in re.finditer(r"<style[^>]*>(.*?)</style>", text, flags=re.S):
            css_classes.extend(css_component_classes(m.group(1), r))
    by_class = {}
    for c in css_classes:
        by_class.setdefault(c["class"], c)
    for c in by_class.values():
        c["uses"], c["files"], c["tags"], c["visual"], c["implemented_in"] = 0, Counter(), Counter(), visual_set(c["utilities"]), set()
    names = set(by_class)
    attrs = {path: class_strings(text) for path, text in code.items()}

    # existing shared primitive components, and the shared UI folder they live in
    library = []
    for kind, accepted in EXISTING_NAMES.items():
        hits = [c for c in components if c["name"] in accepted]
        hits.sort(key=lambda c: ("/ui/" not in "/" + c["file"], -c["usages"]))
        if hits:
            library.append({"kind": kind, "name": hits[0]["name"], "file": hits[0]["file"], "usages": hits[0]["usages"]})
    existing_by_kind = {x["kind"]: x for x in library}
    existing_files = {x["file"] for x in library}
    # a file that defines a component of a kind (PrimaryButton.tsx) implements it there: reported as a second
    # component, not also as one more hand-written copy
    defines = defaultdict(set)
    for c in components:
        if c["kind"] and c["usages"]:
            defines[c["file"]].add(c["kind"])

    def in_library(path):
        """A file of the shared UI library: it implements primitives, it does not rebuild them."""
        return path in existing_files or "/ui/" in "/" + path

    # components that wrap an input and draw its box: named like one, or exported next to the canonical input,
    # and painting a fill, border or ring themselves. The name alone is not enough: FormControl draws nothing.
    input_file = existing_by_kind.get("input", {}).get("file")
    group_names = {c["name"] for c in components
                   if (INPUT_GROUP_RE.match(c["name"]) or (c["file"] == input_file and c["name"] not in EXISTING_NAMES["input"] and c["kind"] not in ("form", "textarea", "select")))
                   and component_paints(code.get(c["file"], ""), c["name"])}
    left_alone = []

    # pass 1: uses of each component class on screens, and the elements they sit on. A library file using the
    # class (Button.tsx rendering className="btn") implements it; that is not a use.
    for path, items in attrs.items():
        for s, line, tag, _ in items:
            for t in s.split():
                if t in names:
                    if in_library(path):
                        by_class[t]["implemented_in"].add(path)
                        continue
                    by_class[t]["uses"] += 1
                    by_class[t]["files"][path] += 1
                    by_class[t]["tags"][tag or "?"] += 1
    # a class with no telling name (.primary-action) gets its kind from the elements that use it
    for c in by_class.values():
        if c["kind"] is None and c["utilities"] and c["tags"]:
            c["kind"] = kind_from_markup(c["tags"].most_common(1)[0][0], frozenset(c["utilities"]))
    css_classes = [c for c in by_class.values() if c["kind"]]
    for c in css_classes:
        base = by_class.get(c["class"].split("-")[0])
        c["axis"], c["value"] = variant_of(c["class"], base["visual"] if base is not None and base is not c else None, c["visual"])

    headless: dict[str, dict] = {}
    copies, markup, other = [], [], []
    for path, text in code.items():
        hl = headless_usage(text)
        hl_locals = set()
        for prim, info in hl.items():
            hl_locals |= info["locals"]
            if in_library(path):
                headless.setdefault(prim, {"files": {}, "wrappers": []})["wrappers"].append(path)
                continue
            headless.setdefault(prim, {"files": {}, "wrappers": []})["files"][path] = info["parts"]
        if in_library(path):
            continue
        # pass 2: class strings that do not use a component class: hand copies of one, or repeated markup
        for s, line, tag, off in attrs[path]:
            toks = s.split()
            if any(t in names for t in toks):
                continue
            if tag and tag.split(".")[0] in hl_locals:
                continue  # part of a headless primitive: reported with its structure
            if is_toggle(text, off):
                # a selectable chip or tab: a different job from a button. Recorded so the measured side can
                # leave it out of the button looks too.
                if tag and (tag.lower() in ("button", "a", "li", "div", "span", "label") or tag.endswith("Link")):
                    # the components this file declares: the measured side only trusts a class match inside one of them
                    left_alone.append({"kind": "toggle", "file": path, "line": line, "classes": s[:300], "inside": None, "components": sorted(set(re.findall(r"\b(?:function|const|let)\s+([A-Z]\w*)", text))),
                                       "reason": "selectable (a pressed or selected state, or classes that switch between two looks): a chip, tab or switch, not a button"})
                continue
            vis = visual_set(toks)
            best = None
            for c in css_classes:
                if c["axis"] == "part" or len(c["visual"]) < 4:
                    continue
                shared = len(c["visual"] & vis)
                if shared >= max(4, math.ceil(0.7 * len(c["visual"]))) and (best is None or shared / len(c["visual"]) > best[0]):
                    best = (shared / len(c["visual"]), c)
            if best:
                c = best[1]
                extra = sorted(vis - c["visual"])
                copies.append({"of": c["class"], "kind": c["kind"], "file": path, "line": line, "tag": tag, "classes": s[:200], "extra": extra, "missing": sorted(c["visual"] - vis), "colors": [t for t in extra if (classify_token(t) or {}).get("category") == "color"]})
                continue
            kind = kind_from_markup(tag, frozenset(toks), open_tag(text, off))
            if kind in ("input", "textarea", "select"):
                # an input inside a group component, or one that draws no box itself, is meant to be bare
                group = enclosing_component(text, off, group_names)
                if group or bare_input(toks):
                    left_alone.append({"kind": kind, "file": path, "line": line, "classes": s[:200], "inside": group,
                                       "reason": f"inside {group}, which draws the box" if group else "draws no box of its own (no fill, border or radius): the box belongs to what wraps it"})
                    continue
            look = container_look(tag, toks, open_tag(text, off))
            if look:
                markup.append({"kind": "card", "file": path, "line": line, "tag": tag, "classes": s, "visual": vis, **look})
            elif kind and kind != "card" and len(vis) >= 4:
                if kind.replace("icon-", "") in defines.get(path, ()):
                    continue
                markup.append({"kind": kind, "file": path, "line": line, "tag": tag, "classes": s, "visual": vis})
            elif kind is None and styled_element(tag, toks, vis):
                other.append({"kind": "repeated", "file": path, "line": line, "tag": tag, "classes": s, "visual": vis})

    # primitives written out by hand in several files, grouped into looks (nearly the same classes = one look)
    inline = []
    for kind in sorted({m["kind"] for m in markup}):
        items = [x for x in markup if x["kind"] == kind]
        if kind == "card":
            r = card_source(items)
            if r:
                inline.append(r)
            continue
        fs = sorted({i["file"] for i in items})
        if len(fs) < 2:
            continue
        looks: list[dict] = []
        for m in items:
            for g in looks:
                if len(g["visual"] & m["visual"]) / len(g["visual"] | m["visual"]) >= 0.75:
                    g["items"].append(m)
                    break
            else:
                looks.append({"visual": m["visual"], "items": [m]})
        looks.sort(key=lambda g: -len(g["items"]))
        inline.append({"kind": kind, "uses": len(items), "files": fs, "looks": len(looks), "api": api_evidence(items), "classes": Counter(i["classes"] for i in looks[0]["items"]).most_common(1)[0][0][:200], "locations": [f"{i['file']}:{i['line']}" for i in items][:12]})

    # anything else the screens write out the same way in several files, whatever it is: a nav link, a list
    # row, a section heading. The scan has no word for it; it reports the repetition and leaves the name open.
    repeated = []
    groups: list[dict] = []
    for m in other:
        for g in groups:
            if g["tag"] == m["tag"] and len(g["visual"] & m["visual"]) / len(g["visual"] | m["visual"]) >= 0.75:
                g["items"].append(m)
                break
        else:
            groups.append({"tag": m["tag"], "visual": m["visual"], "items": [m]})
    groups = [g for g in groups if len(g["items"]) >= 3 and len({i["file"] for i in g["items"]}) >= 2]
    groups.sort(key=lambda g: -len(g["items"]))
    for g in groups[:6]:
        items = g["items"]
        repeated.append({"kind": "repeated", "tag": g["tag"], "uses": len(items), "files": sorted({i["file"] for i in items}), "looks": 1, "api": api_evidence(items),
                         "classes": Counter(i["classes"] for i in items).most_common(1)[0][0][:200], "locations": [f"{i['file']}:{i['line']}" for i in items][:12]})

    cands: dict[str, dict] = {}

    def cand(kind, name):
        return cands.setdefault(name, {"name": name, "kind": kind, "uses": 0, "files": set(), "sources": [], "variants": [], "sizes": [], "parts": [], "copies": []})

    for c in css_classes:
        # a pattern, not a one-off: used at least twice, in at least two files
        if c["uses"] < 2 or len(c["files"]) < 2:
            continue
        k = cand(c["kind"], PRIMITIVE_NAMES.get(c["kind"], c["kind"].capitalize()))
        axis, val = c["axis"], c["value"]
        src = {"type": "css-class", "class": c["class"], "file": c["file"], "line": c["line"], "utilities": c["utilities"], "uses": c["uses"], "files": sorted(c["files"]), axis: val}
        if c["implemented_in"]:
            # the library already builds on this class; screens that use the class directly bypass it
            src["implemented_in"] = sorted(c["implemented_in"])
            k.setdefault("implemented_in", set()).update(c["implemented_in"])
        k["sources"].append(src)
        if axis == "part":
            k["parts"].append(val)  # .card-header: structure for the component (CardHeader), not a variant
            continue
        (k["sizes"] if axis == "size" else k["variants"]).append(val)
        k["uses"] += c["uses"]
        k["files"] |= set(c["files"])
    for cp in copies:
        k = cand(cp["kind"], PRIMITIVE_NAMES.get(cp["kind"], cp["kind"].capitalize()))
        k["copies"].append({kk: vv for kk, vv in cp.items() if kk != "kind"})
        k["uses"] += 1
        k["files"].add(cp["file"])
    for r in inline:
        k = cand(r["kind"], PRIMITIVE_NAMES[r["kind"]])
        k["uses"] += r["uses"]
        k["files"] |= set(r["files"])
        k["sources"].append({"type": "inline", **r})
    tags = Counter(r["tag"] for r in repeated)
    seen_tags = Counter()
    for r in repeated:
        seen_tags[r["tag"]] += 1
        k = cand("repeated", f"Repeated <{r['tag']}>" + (f" {seen_tags[r['tag']]}" if tags[r["tag"]] > 1 else ""))
        k["uses"] += r["uses"]
        k["files"] |= set(r["files"])
        k["sources"].append({"type": "inline", **r})
    # a second component doing the job of an existing canonical one (PrimaryButton next to Button)
    for kind, ex in existing_by_kind.items():
        for c in components:
            if c["kind"] == kind and c["name"] != ex["name"] and c["usages"] and c["name"] not in EXISTING_NAMES.get(kind, ()) and "/ui/" not in "/" + c["file"]:
                k = cand(kind, PRIMITIVE_NAMES[kind])
                k["uses"] += c["usages"]
                k["files"] |= set(c["used_in"])
                k["sources"].append({"type": "component", "component": c["name"], "file": c["file"], "uses": c["usages"], "files": c["used_in"]})
    for prim, info in headless.items():
        hand = info["files"]
        kind = prim.lower()
        name = PRIMITIVE_NAMES.get(kind, prim)
        has_wrapper = bool(info["wrappers"]) or kind in existing_by_kind
        if len(hand) < 2 and not (has_wrapper and hand):
            continue
        parts = Counter(p for ps in hand.values() for p in ps)
        part_variants = {}
        for p in parts:
            # a part styled with a component class (<Dialog.Close className="btn">) is a use of that class
            strings = {cls for ps in hand.values() for cls in ps.get(p, []) if cls and not any(t in names for t in cls.split())}
            if strings:
                part_variants[p] = len(strings)
        optional = {"Root", "Portal", "Trigger", "Description"}
        k = cand(kind, name)
        k["uses"] += len(hand)
        k["files"] |= set(hand)
        k["sources"].append({"type": "headless", "primitive": prim, "files": sorted(hand), "wrappers": info["wrappers"], "parts": {p: n for p, n in parts.most_common()}, "part_variants": part_variants, "same_structure": len({frozenset(ps) - optional for ps in hand.values()}) == 1})

    out = []
    for k in cands.values():
        real = [x for x in k["sources"] if not (x["type"] == "css-class" and "part" in x)]
        if not real and len(k["copies"]) < 2:
            continue  # only sub-part classes (.modal-backdrop) or a single copy: not a primitive to ask about
        k["files"] = sorted(k["files"])
        ex = existing_by_kind.get(k["kind"])
        if ex is None and k.get("implemented_in"):
            f = sorted(k["implemented_in"])[0]
            comp = next((c for c in components if c["file"] == f), None)
            ex = {"name": comp["name"] if comp else k["name"], "file": f, "usages": comp["usages"] if comp else 0}
        if ex is None:
            w = next((s["wrappers"][0] for s in k["sources"] if s["type"] == "headless" and s["wrappers"]), None)
            ex = {"name": k["name"], "file": w, "usages": 0} if w else None
        if ex is None and k["kind"] == "icon-button" and "button" in existing_by_kind:
            # shadcn's way: Button with size="icon". Then the icon buttons written by hand do bypass something
            b = existing_by_kind["button"]
            if re.search(r"\bicon\b[\"']?\s*:", code.get(b["file"], "")):
                ex = {**b, "via": 'size "icon"'}
        k["implemented_in"] = sorted(k.get("implemented_in", ()))
        k["existing"] = ex
        k["action"] = "adopt" if ex else "create"
        # the app's own name wins; without one the name is a working label for the report, not a decision
        if ex and ex.get("name") and not ex.get("via"):
            k["name"] = ex["name"]
        k["working_name"] = not (ex and not ex.get("via"))
        words = [f".{x['class']}" for x in k["sources"] if x["type"] == "css-class"] + [x["component"] for x in k["sources"] if x["type"] == "component"] + [x["primitive"] for x in k["sources"] if x["type"] == "headless"] + ([ex["name"]] if ex else [])
        k["app_words"] = list(dict.fromkeys(words))  # what the code already calls it: the place to look for a name
        k["evidence"] = candidate_evidence(k)
        out.append(k)
    out.sort(key=lambda k: (list(PRIMITIVE_NAMES).index(k["kind"]) if k["kind"] in PRIMITIVE_NAMES else 99, -k["uses"]))
    return out, library, left_alone


def card_source(items: list[dict]) -> dict | None:
    """Rounded containers written out by hand, as one source for the Card candidate: the ones that read as
    cards grouped by the paint classes the code writes (fill, border, shadow), padding and radius kept apart
    because they usually belong to the call site, and the ones that are probably not cards with the reason.
    The groups are the app's, not a taxonomy: no look is named here. None when fewer than two files hold one."""
    kept = [i for i in items if not i["left_out"]]
    files = sorted({i["file"] for i in kept})
    if len(files) < 2:
        return None
    loc = lambda xs: [f"{i['file']}:{i['line']}" for i in xs]  # noqa: E731
    top = lambda xs: Counter(i["classes"] for i in xs).most_common(1)[0][0][:200]  # noqa: E731
    paints = []
    for paint in dict.fromkeys(i["paint"] for i in kept):
        xs = [i for i in kept if i["paint"] == paint]
        paints.append({"paint": paint, "uses": len(xs), "files": sorted({i["file"] for i in xs}), "classes": top(xs),
                       "paddings": [p for p, _ in Counter(i["padding"] for i in xs).most_common()], "radii": [r for r, _ in Counter(i["radius"] for i in xs).most_common()], "locations": loc(xs)[:12]})
    paints.sort(key=lambda t: -t["uses"])
    left = []
    for reason in LEFT_OUT:
        xs = [i for i in items if i["left_out"] == reason]
        if xs:
            left.append({"reason": reason, "why": LEFT_OUT[reason], "uses": len(xs), "classes": top(xs), "locations": loc(xs)[:12]})
    return {"kind": "card", "uses": len(kept), "files": files, "looks": len(paints), "api": api_evidence(kept), "paints": paints, "left_out": left, "classes": paints[0]["classes"], "locations": loc(kept)[:12],
            "containers": [{"file": i["file"], "line": i["line"], "classes": i["classes"][:300], "paint": i["paint"], "left_out": i["left_out"]} for i in items[:80]]}


def candidate_evidence(k: dict) -> str:
    """One plain line: what repeats, how often, where."""
    bits = []
    css = [s for s in k["sources"] if s["type"] == "css-class" and "part" not in s]
    part_classes = [s for s in k["sources"] if s["type"] == "css-class" and "part" in s]
    if k.get("implemented_in") and css:
        bits.append(" and ".join(f".{s['class']}" for s in css) + f" used directly {sum(s['uses'] for s in css)} times in {len({f for s in css for f in s['files']})} files, though {', '.join(k['implemented_in'])} is built on it")
        css = []
    if len(css) == 1:
        s = css[0]
        bits.append(f"class .{s['class']}, {s['uses']} use{'s' if s['uses'] != 1 else ''} in {len(s['files'])} file{'s' if len(s['files']) != 1 else ''}")
    elif css:
        bits.append("classes " + " and ".join(f".{s['class']} ({s['uses']} use{'s' if s['uses'] != 1 else ''} in {len(s['files'])} file{'s' if len(s['files']) != 1 else ''})" for s in css))
    for s in k["sources"]:
        if s["type"] == "inline" and s["kind"] == "card":
            n = len(s["files"])
            ps = s["paints"]
            written = ", ".join(f"`{t['paint']}` {t['uses']}" for t in ps[:6]) + (f", … {len(ps) - 6} more" if len(ps) > 6 else "")
            bit = (f"the same card look (`{ps[0]['paint']}`) written out {s['uses']} times in {n} files" if len(ps) == 1 else f"cards written out by hand {s['uses']} times in {n} files, in {len(ps)} looks as the code writes them ({written})")
            varies = [w for w, k in (("padding", "paddings"), ("radius", "radii")) if len({v for t in ps for v in t[k]}) > 1]
            if varies:
                bit += f", {' and '.join(varies)} differ{'s' if len(varies) == 1 else ''} between uses"
            if s["left_out"]:
                bit += f"; {sum(x['uses'] for x in s['left_out'])} more rounded containers left out as not cards (" + ", ".join(f"{x['uses']} {x['reason']}" for x in s["left_out"]) + ")"
            bits.append(bit)
        elif s["type"] == "inline" and s["kind"] == "repeated":
            bits.append(f"the same <{s['tag']}> written out {s['uses']} times in {len(s['files'])} files (`{s['classes'][:90]}`); the code has no name for it")
        elif s["type"] == "inline":
            what = {"button": "buttons", "icon-button": "icon-only buttons (square, no label)", "input": "inputs", "textarea": "text areas", "select": "selects", "card": "cards", "badge": "badges"}.get(s["kind"], s["kind"])
            bits.append(f"the same {s['kind']} classes written out {s['uses']} times in {len(s['files'])} files" if s["looks"] == 1 else f"{what} written out by hand {s['uses']} times in {len(s['files'])} files, in {s['looks']} different looks")
        elif s["type"] == "component":
            bits.append(f"{s['component']} ({s['file']}, {s['uses']} use{'s' if s['uses'] != 1 else ''}) is a second {s.get('kind', k['kind'])} component")
        elif s["type"] == "headless":
            n = len(s["files"])
            parts = " + ".join(p for p in s["parts"] if p not in ("Root", "Portal", "Trigger", "Description"))
            same = f"same {s['primitive']} structure ({parts}) in {n} files" if s["same_structure"] else f"{s['primitive']} ({parts}) assembled by hand in {n} files"
            styled = [f"{p.lower()} identical" if v == 1 else f"{p.lower()} in {v} versions" for p, v in s["part_variants"].items() if p in ("Overlay", "Content", "Close", "Trigger", "Panel", "Backdrop", "Popup", "Thumb", "Track", "Range")]
            bits.append(same + (f" ({', '.join(styled)})" if styled else ""))
    if part_classes:
        bits.append("parts " + ", ".join(f".{s['class']}" for s in part_classes))
    if k["copies"]:
        cp = k["copies"]
        hint = sorted({c for x in cp for c in x["colors"]})
        bits.append(f"{len(cp)} hand-copied variant{'s' if len(cp) != 1 else ''}" + (f" ({', '.join(hint)})" if hint else "") + f" at {', '.join(x['file'] + ':' + str(x['line']) for x in cp[:3])}")
    if k.get("existing") and k["existing"].get("file") and not k.get("implemented_in"):
        ex = k["existing"]
        bits.append(f"{ex['name']} already has {ex['via']} at {ex['file']}; these bypass it" if ex.get("via") else f"{ex['name']} already exists at {ex['file']}; these bypass it")
    elif k["kind"] == "icon-button":
        bits.append("a look of their own, not copies of the labelled button")
    return f"{k['name']}: " + "; ".join(bits)


# ---------------------------------------------------------------- scan

def scan(root: str) -> dict:
    root = os.path.abspath(root)
    files = sorted(walk(root))
    project = detect_project(root, [rel(root, f) for f in files])
    routes = detect_routes(root, files, project)
    tw: dict[str, dict] = {}
    variants = Counter()
    css_found = defaultdict(lambda: defaultdict(lambda: {"count": 0, "locations": []}))
    custom_props: dict[str, list] = defaultdict(list)
    var_uses = Counter()
    inline = []
    v4_theme_files, v3_directives, imports_tailwind = [], [], []
    fonts_next = []

    def add_tw(c, tok, path, line):
        key = tok
        e = tw.setdefault(key, {"token": tok, "category": c["category"], "kind": c["kind"], "prefix": c["prefix"], "value": c["value"], "variants": c["variants"], "count": 0, "files": {}, "lines": []})
        e["count"] += 1
        e["files"][path] = e["files"].get(path, 0) + 1
        if len(e["lines"]) < 8:
            e["lines"].append(f"{path}:{line}")
        for v in c["variants"]:
            variants[v] += 1

    def add_css(found, path):
        for cat, items in found.items():
            if cat == "custom_props":
                for prop, val, line in items:
                    custom_props[prop].append({"value": val, "file": path, "line": line})
                continue
            if cat == "var_uses":
                for v, line, prop in items:
                    var_uses[v] += 1
                continue
            for item in items:
                val, line = item[0], item[1]
                prop = item[2] if len(item) > 2 else None
                e = css_found[cat][val]
                e["count"] += 1
                if len(e["locations"]) < 8:
                    e["locations"].append(f"{path}:{line}" + (f" ({prop})" if prop else ""))

    breakpoints = Counter()
    for f in files:
        path = rel(root, f)
        ext = os.path.splitext(f)[1].lower()
        text = read(f)
        if not text:
            continue
        if ext in CODE_EXT:
            for cls, _, _, _ in class_strings(text):
                for tok in cls.split():
                    for v in split_variants(tok)[0]:
                        if v in BREAKPOINTS or v.startswith(("max-", "min-")):
                            breakpoints[v] += 1
        if ext in STYLE_EXT:
            if "@theme" in text:
                v4_theme_files.append(path)
            if re.search(r"@tailwind\s+(base|components|utilities)", text):
                v3_directives.append(path)
            if re.search(r"@import\s+[\"']tailwindcss[\"']", text):
                imports_tailwind.append(path)
            add_css(scan_css_text(text, "stylesheet"), path)
            for c, tok, line in scan_tailwind(text, is_markup=False):
                if "@apply" in text:
                    add_tw(c, tok, path, line)
            continue
        is_markup = ext in (".vue", ".svelte", ".astro", ".html", ".mdx")
        for c, tok, line in scan_tailwind(text, is_markup):
            add_tw(c, tok, path, line)
        for m in re.finditer(r"<style[^>]*>(.*?)</style>", text, flags=re.S):
            add_css(scan_css_text(m.group(1), "style-block"), path)
        if re.search(r"\b(styled|css|keyframes|createGlobalStyle)(\.[a-zA-Z0-9]+|\([^)]*\))?`", text):
            for m in re.finditer(r"\b(?:styled|css|createGlobalStyle)(?:\.[a-zA-Z0-9]+|\([^)]*\))?`((?:[^`\\]|\\.)*)`", text, flags=re.S):
                add_css(scan_css_text(re.sub(r"\$\{[^}]*\}", "0", m.group(1)), "css-in-js"), path)
        for item in scan_inline_styles(text, path):
            inline.append(item)
        for m in re.finditer(r"from\s+[\"']next/font/(google|local)[\"']", text):
            for fm in re.finditer(r"import\s*\{([^}]*)\}\s*from\s*[\"']next/font/google[\"']", text):
                fonts_next.extend(n.strip() for n in fm.group(1).split(",") if n.strip())
            if m.group(1) == "local":
                fonts_next.append("local font (next/font/local)")

    components = find_components(root, files)
    candidates, library, left_alone = find_component_candidates(root, files, components, project)

    # categories summary
    by_cat: dict[str, dict] = defaultdict(dict)
    for tok, e in tw.items():
        by_cat[e["category"]][tok] = e

    def family_of(e):
        m = re.match(r"^([a-z]+)-(\d{2,3})(?:/.*)?$", e["value"])
        return m.group(1) if m else None

    grey_families = Counter()
    palette_families = Counter()
    for tok, e in by_cat.get("color", {}).items():
        fam = family_of(e)
        if fam:
            palette_families[fam] += e["count"]
            if fam in GREY_FAMILIES:
                grey_families[fam] += e["count"]
    arbitrary = {cat: {tok: e["count"] for tok, e in toks.items() if e["kind"] == "arbitrary"} for cat, toks in by_cat.items()}
    arbitrary = {k: v for k, v in arbitrary.items() if v}

    def off_grid(value: str) -> bool:
        m = re.match(r"^\[(-?\d*\.?\d+)(px|rem)\]$", value)
        if not m:
            return False
        n, unit = float(m.group(1)), m.group(2)
        px = n if unit == "px" else n * 16
        return abs(px / 4 - round(px / 4)) > 1e-6 and px not in (1, 2)

    off_grid_spacing = {tok: e["count"] for tok, e in by_cat.get("spacing", {}).items() if off_grid(e["value"])}
    off_grid_css = {val: e["count"] for val, e in css_found.get("spacing", {}).items() if off_grid(f"[{val}]")}
    kinds = defaultdict(list)
    for c in components:
        if c["kind"]:
            kinds[c["kind"]].append(c)
    duplicate_kinds = {k: [{"name": c["name"], "file": c["file"], "usages": c["usages"]} for c in v] for k, v in kinds.items() if len(v) > 1 and k not in ("layout", "form", "icon", "link", "nav", "list", "heading")}
    token_colors = {tok: e["count"] for tok, e in by_cat.get("color", {}).items() if e["kind"] == "token"}
    palette_colors = sum(e["count"] for e in by_cat.get("color", {}).values() if e["kind"] == "palette")
    arbitrary_colors = sum(e["count"] for e in by_cat.get("color", {}).values() if e["kind"] == "arbitrary")
    semantic_props = {k: v for k, v in custom_props.items() if not re.match(r"^--(color|font|text|spacing|radius|shadow|breakpoint|container|leading|tracking|ease|animate|blur|perspective|aspect|default|inset-shadow|drop-shadow)-(red|orange|amber|yellow|lime|green|emerald|teal|cyan|sky|blue|indigo|violet|purple|fuchsia|pink|rose|slate|gray|zinc|neutral|stone)-\d+$", k)}
    tw_version = project.get("tailwind_version")
    if tw_version is None and (v4_theme_files or imports_tailwind):
        tw_version = "4"
    if tw_version is None and v3_directives:
        tw_version = "3"

    return {
        "version": 1,
        "root": root,
        "files_scanned": len(files),
        "project": {**project, "tailwind_version": tw_version, "tailwind_v4_theme_files": v4_theme_files, "tailwind_v3_directive_files": v3_directives, "tailwind_import_files": imports_tailwind, "next_fonts": sorted(set(fonts_next))},
        "routes": routes,
        "components": components,
        "component_candidates": candidates,
        "component_left_alone": left_alone,
        "component_library": library,
        "tailwind": {
            "by_category": {cat: dict(sorted(toks.items(), key=lambda kv: -kv[1]["count"])) for cat, toks in by_cat.items()},
            "variants": dict(variants.most_common()),
            "palette_families": dict(palette_families.most_common()),
        },
        "css": {cat: dict(sorted(vals.items(), key=lambda kv: -kv[1]["count"])) for cat, vals in css_found.items()},
        "custom_props": {k: v for k, v in sorted(custom_props.items())},
        "var_uses": dict(var_uses.most_common()),
        "inline_styles": inline,
        "drift_signals": {
            "grey_families": dict(grey_families.most_common()),
            "palette_families": dict(palette_families.most_common()),
            "arbitrary_values": arbitrary,
            "off_grid_spacing": {**off_grid_spacing, **off_grid_css},
            "radius_values": sorted({e["value"] for e in by_cat.get("radius", {}).values()} | set(css_found.get("radius", {}).keys())),
            "shadow_values": sorted({e["value"] for e in by_cat.get("shadow", {}).values()} | set(css_found.get("shadow", {}).keys())),
            "font_sizes": sorted({e["value"] for e in by_cat.get("font_size", {}).values()} | set(css_found.get("font_size", {}).keys())),
            "font_weights": sorted({e["value"] for e in by_cat.get("font_weight", {}).values()} | set(css_found.get("font_weight", {}).keys())),
            "duplicate_component_kinds": duplicate_kinds,
            "semantic_tokens_defined": sorted(semantic_props.keys()),
            "semantic_token_classes": token_colors,
            "raw_palette_color_uses": palette_colors,
            "arbitrary_color_uses": arbitrary_colors,
            "inline_style_count": len(inline),
            "dark_variant_uses": variants.get("dark", 0),
            "breakpoint_variant_uses": dict(breakpoints.most_common()),
            "state_variant_uses": {k: v for k, v in variants.items() if k in ("hover", "focus", "focus-visible", "active", "disabled", "group-hover", "focus-within", "aria-selected", "data-[state=open]")},
        },
    }


# ---------------------------------------------------------------- markdown

def to_markdown(scan_result: dict) -> str:
    p = scan_result["project"]
    d = scan_result["drift_signals"]
    tw = scan_result["tailwind"]["by_category"]
    lines = []
    a = lines.append
    a(f"# Source scan: {p.get('name') or os.path.basename(scan_result['root'])}")
    a("")
    a(f"Files scanned: {scan_result['files_scanned']}")
    a("")
    a("## Project")
    a("")
    a(f"- Framework: {p.get('framework')} {p.get('framework_version') or ''}; React {p.get('react') or 'n/a'}; TypeScript: {p.get('typescript')}")
    a(f"- Styling: {', '.join(p.get('styling') or []) or 'none detected'}; Tailwind v{p.get('tailwind_version') or '?'}" + (f" (@theme in {', '.join(p['tailwind_v4_theme_files'])})" if p.get("tailwind_v4_theme_files") else "") + (f" (config: {', '.join(p['tailwind_config'])})" if p.get("tailwind_config") else ""))
    a(f"- shadcn/ui: {'yes, style ' + str(p['shadcn'].get('style')) + ', css ' + str(p['shadcn'].get('css')) if p['shadcn'].get('present') else 'no'}")
    a(f"- UI libraries: {', '.join(p.get('ui_libraries') or []) or 'none'}; icons: {', '.join(p.get('icon_libraries') or []) or 'none'}; class helpers: {', '.join(p.get('class_helpers') or []) or 'none'}; motion: {', '.join(p.get('motion_libraries') or []) or 'none'}")
    a(f"- Fonts: {', '.join(p.get('next_fonts') or []) or 'no next/font'}; packages: {', '.join(p.get('font_packages') or []) or 'none'}; CSS font-family values: {', '.join(list(scan_result['css'].get('font_family', {}).keys())[:6]) or 'none'}")
    a(f"- Package manager: {p.get('package_manager')}; scripts: {', '.join(f'{k}: `{v}`' for k, v in (p.get('scripts') or {}).items())}")
    a(f"- Storybook: {p.get('storybook')}; browser drivers: {', '.join(p.get('browser_drivers') or []) or 'none'}; testing: {', '.join(p.get('testing') or []) or 'none'}")
    a(f"- Docs present: {', '.join(k for k, v in p['docs'].items() if v) or 'none'}; workspaces: {', '.join(p.get('workspaces') or []) or 'none'}")
    a("")
    a("## Routes")
    a("")
    routes = scan_result["routes"]
    if routes:
        for r in routes[:60]:
            a(f"- `{r['path']}` ({r['file']})")
        if len(routes) > 60:
            a(f"- ... {len(routes) - 60} more")
    else:
        a("- none detected from files; look at the router configuration by hand")
    a("")
    a("## Components")
    a("")
    comps = scan_result["components"]
    a(f"{len(comps)} exported components. Most used:")
    a("")
    a("| Component | File | Uses | Files | Kind | Notes |")
    a("|---|---|---|---|---|---|")
    for c in comps[:40]:
        notes = ", ".join(x for x in (("cva" if c["uses_cva"] else ""), ("forwardRef" if c["forward_ref"] else ""), ("variants: " + ", ".join(c["variants"]) if c["variants"] else "")) if x)
        a(f"| {c['name']} | {c['file']} | {c['usages']} | {len(c['used_in'])} | {c['kind'] or ''} | {notes} |")
    if len(comps) > 40:
        a(f"\n... {len(comps) - 40} more in the JSON.")
    if d["duplicate_component_kinds"]:
        a("")
        a("Several implementations of the same kind:")
        a("")
        for kind, items in d["duplicate_component_kinds"].items():
            a(f"- **{kind}**: " + "; ".join(f"{i['name']} ({i['file']}, {i['usages']} uses)" for i in items))
    a("")
    a("## Component candidates")
    a("")
    lib = scan_result.get("component_library") or []
    if lib:
        a("Shared primitives that exist: " + ", ".join(f"{x['name']} ({x['file']}, {x['usages']} uses)" for x in lib) + ".")
        a("")
    cands = scan_result.get("component_candidates") or []
    if cands:
        a("What the screens write out repeatedly instead of sharing (from source, so closed dialogs and unmeasured states count). These are observations to put to the owner, not components to build:")
        a("")
        for k in cands:
            a(f"- **{k['evidence']}**. {k['uses']} uses in {len(k['files'])} files; {'the app has ' + k['existing']['file'] + ' for this' if k['action'] == 'adopt' else 'no component yet'}." + (f" \"{k['name']}\" is a working label, not a name to impose" + (f"; the code calls it {', '.join(w for w in k['app_words'] if w != k['name'])}" if [w for w in k.get("app_words", []) if w != k["name"]] else "") + "." if k.get("working_name") else ""))
    else:
        a("- none: no CSS component classes, repeated class strings or hand-assembled headless primitives")
    apis = [(k["name"], src["api"]) for k in cands for src in k["sources"] if src["type"] == "inline" and src.get("api") and api_line(src["api"])]
    if apis:
        a("")
        a("What the hand-written uses share and where they differ (the material for each component's API; props and names are for you and the owner to settle):")
        a("")
        for name, api in apis:
            a(f"- {name}: {api_line(api)}")
    for k in cands:
        for src in k["sources"]:
            if src["type"] == "inline" and src["kind"] == "card":
                a("")
                a("Card, by the paint classes the code writes (fill, border, shadow). The left-out reasons are guesses; confirm against the screens, see deciding.md:")
                a("")
                for t in src["paints"]:
                    a(f"- `{t['paint']}` ×{t['uses']}" + (f"; paddings {', '.join(t['paddings'])}" if len(t["paddings"]) > 1 else "") + (f"; radii {', '.join(t['radii'])}" if len(t["radii"]) > 1 else "") + f" ({', '.join(t['locations'][:6])}{', …' if t['uses'] > 6 else ''})")
                for x in src["left_out"]:
                    a(f"- left out ×{x['uses']}, {x['why']} ({', '.join(x['locations'][:6])}{', …' if x['uses'] > 6 else ''})")
    alone = [x for x in scan_result.get("component_left_alone") or [] if x["kind"] != "toggle"]
    toggles = [x for x in scan_result.get("component_left_alone") or [] if x["kind"] == "toggle"]
    if alone:
        a("")
        a("Left alone as intended, not rebuilt primitives:")
        a("")
        for x in alone[:20]:
            a(f"- {x['kind']} at {x['file']}:{x['line']}: {x['reason']}")
        if len(alone) > 20:
            a(f"- ... {len(alone) - 20} more in the JSON")
    if toggles:
        a("")
        a(f"Selectable, not buttons ({len(toggles)}: a pressed or selected state, or classes that switch between two looks): " + ", ".join(f"{x['file']}:{x['line']}" for x in toggles[:12]) + (", …" if len(toggles) > 12 else "") + ".")
    a("")
    a("## Tailwind usage")
    a("")
    if not tw:
        a("No Tailwind utilities found.")
    else:
        colors = tw.get("color", {})
        a(f"- Colour utilities: {sum(e['count'] for e in colors.values())} uses, {len(colors)} distinct. Raw palette: {d['raw_palette_color_uses']}; arbitrary: {d['arbitrary_color_uses']}; semantic tokens: {sum(d['semantic_token_classes'].values())} ({', '.join(list(d['semantic_token_classes'])[:8])})")
        a(f"- Palette families: {', '.join(f'{k} {v}' for k, v in d['palette_families'].items())}")
        a(f"- Grey families mixed: {len(d['grey_families'])} ({', '.join(f'{k} {v}' for k, v in d['grey_families'].items())})")
        top = sorted(colors.items(), key=lambda kv: -kv[1]["count"])[:25]
        a("- Top colour classes: " + ", ".join(f"`{t}` {e['count']}" for t, e in top))
        a(f"- Font sizes: {', '.join(d['font_sizes'])}")
        a(f"- Font weights: {', '.join(d['font_weights'])}")
        a(f"- Radii: {', '.join(d['radius_values'])}")
        a(f"- Shadows: {', '.join(d['shadow_values'])}")
        sp = tw.get("spacing", {})
        a(f"- Spacing utilities: {sum(e['count'] for e in sp.values())} uses, {len(sp)} distinct; off-grid: {', '.join(f'`{k}` {v}' for k, v in d['off_grid_spacing'].items()) or 'none'}")
        a(f"- Variants: dark {d['dark_variant_uses']}; breakpoints {d['breakpoint_variant_uses']}; states {d['state_variant_uses']}")
        if d["arbitrary_values"]:
            a("- Arbitrary values:")
            for cat, toks in d["arbitrary_values"].items():
                a(f"  - {cat}: " + ", ".join(f"`{t}` {n}" for t, n in sorted(toks.items(), key=lambda kv: -kv[1])[:20]))
    a("")
    a("## CSS values")
    a("")
    css = scan_result["css"]
    if any(css.values()):
        for cat in ("colors", "spacing", "radius", "font_size", "shadow", "font_family", "duration", "border_width"):
            vals = css.get(cat, {})
            if vals:
                a(f"- {cat}: " + ", ".join(f"`{v}` {e['count']}" for v, e in list(vals.items())[:15]))
    else:
        a("- none outside Tailwind classes")
    cp = scan_result["custom_props"]
    a("")
    a(f"## Custom properties ({len(cp)} declared)")
    a("")
    semantic = d["semantic_tokens_defined"]
    if semantic:
        for k in semantic[:60]:
            locs = cp[k]
            a(f"- `{k}`: {locs[0]['value'][:60]} ({locs[0]['file']}:{locs[0]['line']}" + (f", +{len(locs) - 1} more" if len(locs) > 1 else "") + f"; used {scan_result['var_uses'].get(k, 0)}x via var())")
        if len(semantic) > 60:
            a(f"- ... {len(semantic) - 60} more")
    else:
        a("- no semantic tokens declared")
    a("")
    a(f"## Inline styles ({len(scan_result['inline_styles'])})")
    a("")
    for i in scan_result["inline_styles"][:20]:
        a(f"- {i['file']}:{i['line']}: `{i['snippet'][:100]}`")
    a("")
    a("## Drift signals")
    a("")
    a(f"- Grey palette families mixed: {len(d['grey_families'])}")
    a(f"- Arbitrary values: {sum(len(v) for v in d['arbitrary_values'].values())} distinct")
    a(f"- Off-grid spacing values: {len(d['off_grid_spacing'])}")
    a(f"- Distinct radii: {len(d['radius_values'])}; shadows: {len(d['shadow_values'])}; font sizes: {len(d['font_sizes'])}; font weights: {len(d['font_weights'])}")
    a(f"- Component kinds with several implementations: {', '.join(d['duplicate_component_kinds']) or 'none'}")
    a(f"- Semantic tokens defined: {len(semantic)}; raw palette colour uses: {d['raw_palette_color_uses']}; arbitrary colour uses: {d['arbitrary_color_uses']}; inline styles: {d['inline_style_count']}")
    a(f"- Dark mode variants used: {d['dark_variant_uses']}")
    return "\n".join(lines) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Scan an app's source for design values, components and stack facts.")
    ap.add_argument("root", nargs="?", default=".", help="app root (default: current directory)")
    ap.add_argument("--out", help="JSON output path (default: <root>/.design-catalog/scan.json)")
    ap.add_argument("--md", action="store_true", help="print a Markdown summary")
    ap.add_argument("--quiet", action="store_true", help="do not print the output path")
    args = ap.parse_args(argv)
    root = os.path.abspath(args.root)
    if not os.path.isdir(root):
        print(f"not a directory: {root}", file=sys.stderr)
        return 1
    result = scan(root)
    out = args.out or os.path.join(root, ".design-catalog", "scan.json")
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(result, fh, indent=1)
    if args.md:
        print(to_markdown(result))
    if not args.quiet:
        print(f"scan written to {out}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
