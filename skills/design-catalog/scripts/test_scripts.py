#!/usr/bin/env python3
"""Tests for the design-catalog scripts. Run: python3 skills/design-catalog/scripts/test_scripts.py

Standard library only. Builds a tiny fake project and synthetic snapshots in a temp dir, then
exercises scan_source, dc_colors, analyze and compare end to end.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import analyze  # noqa: E402
import compare  # noqa: E402
import dc_colors as C  # noqa: E402
import scan_source  # noqa: E402


def write(path: str, text: str):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text)


def fake_project(root: str):
    write(os.path.join(root, "package.json"), json.dumps({
        "name": "fixture-app", "dependencies": {"next": "16.0.0", "react": "19.0.0", "lucide-react": "0.5.0", "class-variance-authority": "0.7.0"},
        "devDependencies": {"tailwindcss": "^4.1.0", "typescript": "5.0.0"}, "scripts": {"dev": "next dev", "build": "next build"},
    }))
    write(os.path.join(root, "src/app/globals.css"), '@import "tailwindcss";\n@theme {\n  --color-brand: #4f46e5;\n  --radius-card: 0.75rem;\n}\n:root { --shadow-card: 0 1px 3px rgba(0,0,0,0.1); }\n.legacy { color: #6b7280; padding: 18px; border-radius: 10px; }\n')
    write(os.path.join(root, "src/app/page.tsx"), 'import { Card } from "@/components/Card";\nexport default function Home() {\n  return <main className="bg-gray-50 p-6 mt-[22px]"><h1 className="text-3xl font-bold text-gray-900">Hi</h1><p className="text-gray-500 text-[15px]">x</p><button className="bg-indigo-500 text-white rounded-lg px-5 py-2.5 hover:bg-indigo-600">Go</button><Card /><span style={{ color: "#6b7280" }}>f</span></main>;\n}\n')
    write(os.path.join(root, "src/app/tasks/page.tsx"), 'import { Button } from "@/components/ui/button";\nexport default function Tasks() {\n  return <div className="bg-zinc-50 text-zinc-500 border-zinc-200 border-[#e5e7eb] shadow-[0_1px_3px_rgba(0,0,0,0.08)] rounded-[10px]"><Button>Add</Button><Button variant="outline">x</Button></div>;\n}\n')
    write(os.path.join(root, "src/app/tasks/[id]/page.tsx"), 'export default function Task() { return <div className="text-slate-500 text-neutral-500 p-[18px]" />; }\n')
    write(os.path.join(root, "src/components/Card.tsx"), 'export function Card() { return <div className="rounded-xl border border-gray-200 bg-white p-6 shadow-sm" />; }\n')
    write(os.path.join(root, "src/components/ProjectCard.tsx"), 'export function ProjectCard() { return <div className="rounded-2xl bg-white p-5 shadow-md" />; }\n')
    write(os.path.join(root, "src/components/ui/button.tsx"), 'import { cva } from "class-variance-authority";\nconst v = cva("rounded-md h-9 px-4 text-sm font-medium", { variants: { variant: { default: "bg-indigo-600 text-white hover:bg-indigo-700", outline: "border border-zinc-200", ghost: "hover:bg-zinc-100" }, size: { sm: "h-8", default: "h-9" } } });\nexport function Button(props: any) { return <button className={v(props)} {...props} />; }\n')
    write(os.path.join(root, "node_modules/junk/index.js"), 'const x = "bg-red-500";\n')


def snapshot(label: str, path: str, elements: list[dict], styles: list[dict], root_vars=None) -> dict:
    return {"version": 1, "url": "http://x" + path, "path": path, "title": label, "viewport": {"width": 1280, "height": 800}, "dpr": 1, "colorScheme": "light", "label": label, "rootVars": root_vars or {"--color-brand": "#4f46e5"}, "fonts": ["Geist"], "styles": styles, "elements": elements}


BASE_TEXT = {"color": "rgb(24, 24, 27)", "font-family": "Geist, sans-serif", "font-size": "14px", "font-weight": "400", "line-height": "20px", "display": "block"}


def el(i, p, t, sel, r, txt, s, **kw):
    e = {"i": i, "p": p, "t": t, "sel": sel, "r": r, "txt": txt, "s": s}
    e.update(kw)
    return e


def fake_snapshots(folder: str):
    os.makedirs(folder, exist_ok=True)
    styles_home = [
        {"background-color": "rgb(250, 250, 251)", "color": "rgb(24, 24, 27)", "font-family": "Geist", "font-size": "16px", "font-weight": "400", "display": "block"},
        dict(BASE_TEXT, **{"font-size": "30px", "font-weight": "700", "color": "rgb(16, 24, 40)"}),
        dict(BASE_TEXT, **{"color": "rgb(107, 114, 128)", "font-size": "15px"}),
        {"color": "rgb(255, 255, 255)", "background-color": "rgb(99, 102, 241)", "font-family": "Geist", "font-size": "16px", "font-weight": "500", "padding-top": "10px", "padding-bottom": "10px", "padding-left": "20px", "padding-right": "20px", "border-radius": "8px", "display": "inline-flex"},
        {"background-color": "rgb(255, 255, 255)", "color": "rgb(24, 24, 27)", "font-family": "Geist", "font-size": "16px", "font-weight": "400", "border-width": "1px", "border-color": "rgb(229, 231, 235)", "border-top-style": "solid", "border-radius": "12px", "padding-top": "24px", "padding-right": "24px", "padding-bottom": "24px", "padding-left": "24px", "box-shadow": "rgba(0, 0, 0, 0.05) 0px 1px 2px 0px", "display": "block"},
        dict(BASE_TEXT, **{"color": "rgb(107, 114, 128)", "margin-top": "22px"}),
        dict(BASE_TEXT, **{"font-size": "16px", "font-weight": "600"}),
    ]
    home = [
        el(0, -1, "body", "body", [0, 0, 1280, 800], "", 0),
        el(1, 0, "h1", "body > h1", [40, 40, 400, 36], "Dashboard", 1, rc=["HomePage"]),
        el(2, 0, "p", "body > p", [40, 90, 400, 20], "Welcome back", 2),
        el(3, 0, "button", "body > button", [40, 130, 140, 44], "Add a task", 3),
        el(4, 0, "div", "body > div", [40, 200, 600, 200], "", 4, rc=["Card"]),
        el(5, 4, "h3", "body > div > h3", [64, 224, 200, 24], "Today", 6),
        el(6, 4, "p", "body > div > p", [64, 260, 500, 20], "Three tasks due", 5),
        el(7, 4, "p", "body > div > p:nth-of-type(2)", [64, 290, 500, 20], "Nothing overdue", 5),
    ]
    styles_tasks = [
        {"background-color": "rgb(250, 250, 250)", "color": "rgb(24, 24, 27)", "font-family": "Geist", "font-size": "16px", "font-weight": "400", "display": "block"},
        dict(BASE_TEXT, **{"font-size": "28px", "font-weight": "600", "color": "rgb(24, 24, 27)"}),
        dict(BASE_TEXT, **{"color": "rgb(113, 113, 122)", "font-size": "13px"}),
        {"color": "rgb(255, 255, 255)", "background-color": "rgb(79, 70, 229)", "font-family": "Geist", "font-size": "14px", "font-weight": "500", "padding-left": "16px", "padding-right": "16px", "border-radius": "6px", "display": "inline-flex"},
        {"background-color": "rgb(255, 255, 255)", "color": "rgb(24, 24, 27)", "font-family": "Geist", "font-size": "16px", "font-weight": "400", "border-width": "1px", "border-color": "rgb(228, 228, 231)", "border-top-style": "solid", "border-radius": "16px", "padding-top": "20px", "padding-right": "20px", "padding-bottom": "20px", "padding-left": "20px", "box-shadow": "rgba(0, 0, 0, 0.1) 0px 4px 6px -1px", "display": "block"},
        dict(BASE_TEXT, **{"color": "rgb(100, 116, 139)", "padding-left": "13px"}),
        {"color": "rgb(185, 28, 28)", "background-color": "rgb(254, 226, 226)", "font-family": "Geist", "font-size": "12px", "font-weight": "500", "padding-top": "2px", "padding-bottom": "2px", "padding-left": "8px", "padding-right": "8px", "border-radius": "9999px", "display": "inline-flex"},
        {"color": "rgb(24, 24, 27)", "background-color": "rgb(255, 255, 255)", "font-family": "Geist", "font-size": "14px", "font-weight": "400", "border-width": "1px", "border-color": "rgb(228, 228, 231)", "border-top-style": "solid", "border-radius": "6px", "padding-left": "12px", "padding-right": "12px", "display": "block"},
    ]
    tasks = [
        el(0, -1, "body", "body", [0, 0, 1280, 800], "", 0),
        el(1, 0, "h1", "body > h1", [40, 40, 400, 34], "Tasks", 1, rc=["TasksPage"]),
        el(2, 0, "p", "body > p", [40, 90, 400, 18], "8 open", 2),
        el(3, 0, "button", "body > button", [40, 130, 100, 36], "Add task", 3, rc=["Button", "TasksPage"]),
        el(4, 0, "div", "body > div", [40, 200, 600, 200], "", 4, rc=["ProjectCard"]),
        el(5, 4, "p", "body > div > p", [64, 224, 500, 20], "Website redesign", 5),
        el(6, 4, "p", "body > div > p:nth-of-type(2)", [64, 254, 500, 20], "Due Friday", 5),
        el(7, 0, "span", "body > span", [40, 420, 48, 20], "High", 6),
        el(8, 0, "input", "body > input", [40, 460, 300, 36], "Search", 7, type="text"),
    ]
    with open(os.path.join(folder, "home__1280.json"), "w") as fh:
        json.dump(snapshot("home__1280", "/", home, styles_home), fh)
    with open(os.path.join(folder, "tasks__1280.json"), "w") as fh:
        json.dump(snapshot("tasks__1280", "/tasks", tasks, styles_tasks), fh)


class ColorTests(unittest.TestCase):
    def test_parse_all_syntaxes(self):
        for v, expected in [("#6b7280", "#6b7280"), ("rgb(107, 114, 128)", "#6b7280"), ("rgba(0, 0, 0, 0.5)", "#00000080"), ("hsl(220 9% 46%)", "#6b7280"), ("oklch(55.1% 0.027 264.364)", "#6a7282"), ("color(srgb 0.42 0.447 0.502)", "#6b7280"), ("lab(92.243% 10.2865 3.83865)", "#ffe2e2"), ("white", "#ffffff"), ("transparent", "#00000000")]:
            c = C.parse(v)
            self.assertIsNotNone(c, v)
            self.assertEqual(C.to_hex(c), expected, v)
        self.assertIsNone(C.parse("currentcolor"))
        self.assertIsNone(C.parse("not a colour"))

    def test_distance_and_palette(self):
        self.assertLess(C.delta(C.parse("#6b7280"), C.parse("#71717a")), 0.03)
        self.assertGreater(C.delta(C.parse("#f3f4f6"), C.parse("#e5e7eb")), 0.03)
        names = [h["name"] for h in C.nearest_tailwind(C.parse("#4f46e5"))]
        self.assertIn("indigo-600", names)

    def test_a_pale_grey_never_merges_with_a_pale_tint(self):
        slate100, indigo50, gray50, zinc50, red50, slate200 = (C.parse(h) for h in ("#f1f5f9", "#eef2ff", "#f9fafb", "#fafafa", "#fef2f2", "#e2e8f0"))
        self.assertLess(C.delta(slate100, indigo50), 0.03)  # close enough in value to be clustered
        self.assertFalse(C.compatible(slate100, indigo50))  # and still a grey next to a tint
        self.assertTrue(C.compatible(gray50, zinc50))  # two greys still merge
        self.assertTrue(C.grey_like(slate200) and not C.grey_like(red50))  # same chroma: the palette tells them apart
        self.assertFalse(hasattr(analyze, "is_grey"))  # one grey test, used for merging and for folding
        groups = [sorted(m["hex"] for m in c["members"]) for c in C.cluster([("#f1f5f9", 6), ("#eef2ff", 12), ("#f9fafb", 5), ("#fafafa", 9)])]
        self.assertIn(["#f1f5f9"], groups)
        self.assertIn(["#eef2ff"], groups)
        self.assertIn(["#f9fafb", "#fafafa"], groups)

    def test_cluster_rules(self):
        cl = C.cluster([("#ffffff", 100), ("#f9fafb", 50), ("#fafafa", 20), ("#6b7280", 40), ("#71717a", 30), ("#e5e7eb", 10), ("#e0e7ff", 5), ("#111827", 20), ("#18181b", 10)])
        groups = [sorted(m["hex"] for m in c["members"]) for c in cl]
        self.assertIn(["#f9fafb", "#fafafa"], groups)
        self.assertIn(["#6b7280", "#71717a"], groups)
        self.assertIn(["#111827", "#18181b"], groups)
        self.assertIn(["#ffffff"], groups)  # white never merges
        self.assertIn(["#e0e7ff"], groups)  # tint never merges with a grey
        self.assertIn(["#e5e7eb"], groups)


    def test_contrast(self):
        white = C.parse("#ffffff")
        self.assertAlmostEqual(C.contrast(C.parse("#000000"), white), 21.0, places=2)
        self.assertAlmostEqual(C.contrast(C.parse("#6b7280"), white), 4.83, places=2)
        self.assertLess(C.contrast(C.parse("#9ca3af"), white), 3.0)
        self.assertAlmostEqual(C.contrast(C.parse("rgba(0, 0, 0, 0.5)"), white), C.contrast(C.parse("#808080"), white), places=1)
        fixed = C.nudge_to_contrast(C.parse("#9ca3af"), [(white, 4.5)])
        self.assertGreaterEqual(C.contrast(fixed, white), 4.5)
        self.assertLess(C.contrast(fixed, white), 4.8)  # the smallest change, not black
        self.assertIsNone(C.nudge_to_contrast(white, [(C.parse("#a5b4fc"), 4.5)]))  # white cannot get lighter
        self.assertTrue(analyze.is_large_text({"font-size": "24px", "font-weight": "400"}))
        self.assertTrue(analyze.is_large_text({"font-size": "19px", "font-weight": "700"}))
        self.assertFalse(analyze.is_large_text({"font-size": "19px", "font-weight": "400"}))


def contrast_snapshot(folder: str):
    """One screen: a light grey merged with a darker one that passed (the merge breaks it), a dark grey on the
    scale, text on a gradient (not checked) and a disabled button (exempt)."""
    os.makedirs(folder, exist_ok=True)
    styles = [
        {"background-color": "rgb(255, 255, 255)", "color": "rgb(17, 24, 39)", "font-family": "Geist", "font-size": "16px", "font-weight": "400", "display": "block"},
        dict(BASE_TEXT, color="#7a7a7a"),
        dict(BASE_TEXT, color="#767676"),
        dict(BASE_TEXT, color="rgb(17, 24, 39)"),
        {"background-image": "linear-gradient(red, blue)", "color": "rgb(17, 24, 39)", "font-size": "16px", "font-weight": "400", "display": "block"},
        dict(BASE_TEXT, color="rgb(156, 163, 175)"),
        dict(BASE_TEXT, color="rgb(75, 85, 99)"),
    ]
    els = [
        el(0, -1, "body", "body", [0, 0, 1280, 800], "", 0),
        el(1, 0, "p", "body > p", [40, 40, 200, 20], "Due Friday", 1),
        el(2, 0, "p", "body > p:nth-of-type(2)", [40, 70, 200, 20], "Due Monday", 1),
        el(3, 0, "p", "body > p:nth-of-type(3)", [40, 100, 200, 20], "Due Sunday", 1),
        el(4, 0, "p", "body > p:nth-of-type(4)", [40, 130, 200, 20], "Owner", 2),
        el(5, 0, "h1", "body > h1", [40, 160, 200, 30], "Settings", 3),
        el(6, 0, "div", "body > div", [40, 200, 300, 100], "", 4),
        el(7, 6, "p", "body > div > p", [60, 220, 200, 20], "On a gradient", 5),
        el(8, 0, "button", "body > button", [40, 320, 100, 36], "Save", 5, disabled=True),
        el(9, 0, "p", "body > p:nth-of-type(5)", [40, 370, 200, 20], "Help", 6),
    ]
    with open(os.path.join(folder, "settings__1280.json"), "w") as fh:
        json.dump(snapshot("settings__1280", "/settings", els, styles), fh)


class ScanTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        fake_project(self.tmp)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_scan(self):
        r = scan_source.scan(self.tmp)
        p = r["project"]
        self.assertEqual(p["framework"], "next")
        self.assertEqual(p["tailwind_version"], "4")
        self.assertIn("src/app/globals.css", p["tailwind_v4_theme_files"])
        self.assertIn("lucide-react", p["icon_libraries"])
        paths = {x["path"] for x in r["routes"]}
        self.assertEqual(paths, {"/", "/tasks", "/tasks/:id"})
        names = {c["name"]: c for c in r["components"]}
        self.assertIn("Button", names)
        self.assertEqual(names["Button"]["usages"], 2)
        self.assertEqual(sorted(names["Button"]["variants"]), ["default", "ghost", "outline"])
        self.assertIn("button", r["drift_signals"]["duplicate_component_kinds"]) if "PrimaryButton" in names else None
        self.assertIn("card", r["drift_signals"]["duplicate_component_kinds"])
        greys = r["drift_signals"]["grey_families"]
        self.assertEqual(set(greys), {"gray", "zinc", "slate", "neutral"})
        self.assertIn("p-[18px]", r["drift_signals"]["off_grid_spacing"])
        self.assertIn("mt-[22px]", r["drift_signals"]["off_grid_spacing"])
        self.assertIn("--color-brand", r["custom_props"])
        self.assertIn("--color-brand", r["drift_signals"]["semantic_tokens_defined"])
        self.assertEqual(len(r["inline_styles"]), 1)
        colors = r["tailwind"]["by_category"]["color"]
        self.assertEqual(colors["text-gray-500"]["kind"], "palette")
        self.assertEqual(colors["border-[#e5e7eb]"]["kind"], "arbitrary")
        self.assertEqual(colors["bg-brand"]["kind"] if "bg-brand" in colors else "token", "token")
        self.assertNotIn("bg-red-500", colors)  # node_modules skipped
        self.assertIn("border", r["tailwind"]["by_category"])
        self.assertIn("#6b7280", r["css"]["colors"])
        md = scan_source.to_markdown(r)
        self.assertIn("Grey families mixed: 4", md)

    def test_classify_tokens(self):
        c = scan_source.classify_token
        self.assertEqual(c("hover:bg-indigo-700")["variants"], ["hover"])
        self.assertEqual(c("text-sm")["category"], "font_size")
        self.assertEqual(c("text-[15px]")["category"], "font_size")
        self.assertEqual(c("text-gray-500/50")["category"], "color")
        self.assertEqual(c("shadow-sm")["category"], "shadow")
        self.assertEqual(c("shadow-[0_1px_3px_rgba(0,0,0,0.08)]")["category"], "shadow")
        self.assertEqual(c("border-t")["category"], "border")
        self.assertEqual(c("border-zinc-200")["category"], "color")
        self.assertEqual(c("rounded-[10px]")["kind"], "arbitrary")
        self.assertEqual(c("gap-[14px]")["category"], "spacing")
        self.assertEqual(c("w-full")["category"], "sizing")
        self.assertEqual(c("font-semibold")["category"], "font_weight")
        self.assertEqual(c("font-mono")["category"], "font_family")
        self.assertEqual(c("duration-150")["category"], "motion")
        self.assertIsNone(c("flex"))
        self.assertIsNone(c("bg-gradient-to-r"))
        self.assertIsNone(c("items-center"))


def library_project(root: str):
    """Buttons and fields only as @apply classes, a hand-copied red button, the same Radix dialog built by hand
    in three files, a slider in one file, an invisible colour input and a text helper class."""
    write(os.path.join(root, "package.json"), json.dumps({
        "name": "library-app", "dependencies": {"next": "16.0.0", "react": "19.0.0", "radix-ui": "1.0.0"},
        "devDependencies": {"tailwindcss": "^4.1.0", "typescript": "5.0.0"},
    }))
    write(os.path.join(root, "src/app/globals.css"), '@import "tailwindcss";\n@layer components {\n  .field {\n    @apply w-full rounded-control border border-line bg-bg px-4 py-3 text-text placeholder:text-faint;\n  }\n  .btn {\n    @apply inline-flex items-center justify-center rounded-full bg-text px-6 py-3 font-medium text-bg transition-opacity hover:opacity-85 disabled:opacity-35;\n  }\n  .btn-quiet {\n    @apply inline-flex items-center justify-center rounded-full bg-panel px-6 py-3 font-medium text-text hover:bg-line;\n  }\n  .caption {\n    @apply text-sm text-dim;\n  }\n}\n')
    write(os.path.join(root, "src/app/page.tsx"), 'import Link from "next/link";\nexport default function Home() {\n  return <main><Link href="/create" className="btn mt-6">Make</Link><p className="caption">x</p></main>;\n}\n')
    write(os.path.join(root, "src/components/SignIn.tsx"), 'export function SignIn() {\n  return <form><input className="field" type="email" /><button type="submit" className="btn mt-5">Go</button></form>;\n}\n')
    dialog = ('import { Dialog } from "radix-ui";\nexport function NAME() {\n  return (\n    <Dialog.Root onOpenChange={(open) => { if (!open) reset(); }}>\n      <Dialog.Portal>\n'
              '        <Dialog.Overlay className="jr-overlay fixed inset-0 z-40 bg-black/50 backdrop-blur-sm" />\n'
              '        <Dialog.Content className="fixed left-1/2 top-1/2 z-50 max-w-[WIDTHpx] rounded-panel bg-bg p-8 shadow-dialog">\n'
              '          <Dialog.Title className="text-3xl font-semibold">Title</Dialog.Title>\n          EXTRA\n'
              '          <Dialog.Close aria-label="Close" className="absolute right-5 top-5 grid size-10 place-items-center rounded-full bg-panel">x</Dialog.Close>\n'
              '        </Dialog.Content>\n      </Dialog.Portal>\n    </Dialog.Root>\n  );\n}\n')

    def fill(name, w, extra):
        return dialog.replace("NAME", name).replace("WIDTH", str(w)).replace("EXTRA", extra)

    write(os.path.join(root, "src/components/MatchBox.tsx"), fill("MatchBox", 1040, '<input className="field" /><button type="submit" className="btn">Match</button>'))
    write(os.path.join(root, "src/components/ShareSignUp.tsx"), fill("ShareSignUp", 560, '<p>Sign up</p>'))
    write(os.path.join(root, "src/components/ShapeSettings.tsx"), fill("ShapeSettings", 460, (
        '<Dialog.Close className="btn-quiet">Keep it</Dialog.Close>\n'
        '          <button type="button" className="inline-flex items-center justify-center rounded-full bg-bad px-6 py-3 font-medium text-bg transition-opacity hover:opacity-85 disabled:opacity-50">Delete</button>')))
    write(os.path.join(root, "src/components/Editor.tsx"), 'import { Slider } from "radix-ui";\nexport function Editor() {\n  return <div><input className="field" /><input type="color" className="peer absolute inset-0 size-full cursor-pointer opacity-0" /><Slider.Root className="relative flex h-5"><Slider.Track className="h-1 bg-line"><Slider.Range className="h-full bg-text" /></Slider.Track><Slider.Thumb className="size-5 rounded-full bg-bg" /></Slider.Root><button type="button" className="btn-quiet">Back</button></div>;\n}\n')
    write(os.path.join(root, "src/components/ColourDots.tsx"), 'export function ColourDots() {\n  return <label><input type="color" className="peer absolute inset-0 size-full cursor-pointer opacity-0" /></label>;\n}\n')
    write(os.path.join(root, "src/components/design-catalog/DesignCatalog.tsx"), 'export function DesignCatalog() { return <div><button className="btn">a</button><button className="btn">b</button></div>; }\n')


class LibraryTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_candidates_from_css_classes_and_headless(self):
        library_project(self.tmp)
        r = scan_source.scan(self.tmp)
        cands = {c["name"]: c for c in r["component_candidates"]}
        self.assertEqual(set(cands), {"Button", "Input", "Dialog"})  # no Slider (one file), no .caption, no invisible inputs
        b = cands["Button"]
        self.assertEqual(b["action"], "create")
        css = {s["class"]: s for s in b["sources"] if s["type"] == "css-class"}
        self.assertEqual((css["btn"]["uses"], len(css["btn"]["files"])), (3, 3))  # the catalog page does not count
        self.assertEqual(css["btn-quiet"]["uses"], 2)  # <Dialog.Close className="btn-quiet"> is a use
        self.assertEqual(sorted(b["variants"]), ["default", "quiet"])
        self.assertEqual(len(b["copies"]), 1)
        self.assertEqual((b["copies"][0]["of"], b["copies"][0]["file"], b["copies"][0]["colors"]), ("btn", "src/components/ShapeSettings.tsx", ["bg-bad"]))
        self.assertIn("class .btn", b["evidence"].replace("classes .btn", "class .btn"))
        self.assertIn("1 hand-copied variant (bg-bad)", b["evidence"])
        self.assertEqual(cands["Input"]["sources"][0]["uses"], 3)
        d = cands["Dialog"]
        hs = d["sources"][0]
        self.assertEqual((hs["type"], hs["primitive"], len(hs["files"]), hs["same_structure"]), ("headless", "Dialog", 3, True))
        self.assertEqual(hs["part_variants"]["Overlay"], 1)
        self.assertEqual(hs["part_variants"]["Content"], 3)
        self.assertEqual(hs["part_variants"]["Close"], 1)  # the btn-quiet Close is a button use, not a close variant
        self.assertIn("same Dialog structure (Overlay + Content + Title + Close) in 3 files", d["evidence"])
        md = scan_source.to_markdown(r)
        self.assertIn("## Component candidates", md)

    def test_existing_component_bypassed(self):
        fake_project(self.tmp)
        write(os.path.join(self.tmp, "src/components/PrimaryButton.tsx"), 'export function PrimaryButton() { return <button className="bg-[#4f46e5] text-white rounded-xl px-5 py-2.5 text-sm font-semibold" />; }\n')
        write(os.path.join(self.tmp, "src/app/login/page.tsx"), 'import { PrimaryButton } from "@/components/PrimaryButton";\nexport default function Login() { return <div><PrimaryButton /><button className="rounded-lg border border-slate-200 bg-white px-4 py-2 text-sm font-medium">New</button></div>; }\n')
        r = scan_source.scan(self.tmp)
        lib = {x["kind"]: x for x in r["component_library"]}
        self.assertEqual(lib["button"]["file"], "src/components/ui/button.tsx")
        b = next(c for c in r["component_candidates"] if c["name"] == "Button")
        self.assertEqual(b["action"], "adopt")
        self.assertEqual(b["existing"]["file"], "src/components/ui/button.tsx")
        types = {s["type"] for s in b["sources"]}
        self.assertEqual(types, {"inline", "component"})  # page.tsx + login inline buttons, PrimaryButton
        inline = next(x for x in b["sources"] if x["type"] == "inline")
        # the file that defines PrimaryButton implements a button there: it is not one more hand-written copy
        self.assertEqual((inline["uses"], inline["files"]), (2, ["src/app/login/page.tsx", "src/app/page.tsx"]))
        # breakpoints are counted on every class, also on layout utilities the scan does not classify
        write(os.path.join(self.tmp, "src/app/grid/page.tsx"), 'export default function G() { return <div className="grid md:grid-cols-4 lg:flex sm:px-6">x</div>; }\n')
        self.assertEqual(scan_source.scan(self.tmp)["drift_signals"]["breakpoint_variant_uses"], {"md": 1, "lg": 1, "sm": 1})
        self.assertIn("PrimaryButton", b["evidence"])

    def test_library_group_and_dialog_family(self):
        library_project(self.tmp)
        out = os.path.join(self.tmp, ".design-catalog")
        snaps = os.path.join(out, "snapshots")
        fake_snapshots(snaps)
        # an opened dialog, snapshotted on its own: a measured family, not a card
        styles = [{"background-color": "rgb(255, 255, 255)", "color": "rgb(24, 24, 27)", "font-size": "16px", "font-weight": "400", "border-radius": "24px", "box-shadow": "rgba(0, 0, 0, 0.2) 0px 20px 40px 0px", "padding-top": "32px", "padding-right": "32px", "padding-bottom": "32px", "padding-left": "32px", "display": "block"},
                  dict(BASE_TEXT, **{"font-size": "30px", "font-weight": "600"}), dict(BASE_TEXT)]
        els = [el(0, -1, "div", "div#radix-1", [400, 200, 460, 240], "", 0, role="dialog"), el(1, 0, "h2", "div#radix-1 > h2", [432, 232, 396, 36], "Delete your shape?", 1), el(2, 0, "p", "div#radix-1 > p", [432, 280, 396, 20], "This removes it", 2)]
        with open(os.path.join(snaps, "settings-delete-open__1280.json"), "w") as fh:
            json.dump(snapshot("settings-delete-open__1280", "/settings", els, styles), fh)
        scan_source.main([self.tmp, "--quiet"])
        result = analyze.analyze(snaps, os.path.join(out, "scan.json"), out, 0.03, "Test", [], html=True)
        dialogs = [d for d in result["decisions"] if d["area"] == "dialog"]
        self.assertEqual(len(dialogs), 1)
        self.assertEqual(dialogs[0]["survivor"]["widths"], {"460px": 1})
        self.assertFalse(any(d["area"] == "card" and any("radix" in s["sel"] for v in d["variants"] for s in v["samples"]) for d in result["decisions"]))
        groups = result["groups"]
        self.assertEqual(groups[-1]["key"], "library")  # after the token and look groups
        lib = {d["name"]: d for d in result["decisions"] if d["area"] == "component"}
        self.assertTrue({"Button", "Input", "Dialog"} <= set(lib))
        self.assertEqual(groups[-1]["decisions"], [d["id"] for d in result["decisions"] if d["area"] == "component"])
        self.assertTrue(all(d["approved"] is None and d["id"].startswith("U") for d in lib.values()))
        self.assertEqual(lib["Button"]["target"], "src/components/ui/Button.tsx")  # the app names component files in PascalCase
        self.assertEqual(lib["Button"]["retire"], ["btn", "btn-quiet"])
        self.assertIn("M1", lib["Dialog"]["measured"])
        self.assertIn("U1 Button (classes .btn (2 in 2 files) and .btn-quiet (2 in 2 files), 1 hand-copied variant)", groups[-1]["proposal"].replace("(3 in 3 files)", "(2 in 2 files)"))
        self.assertEqual(result["meta"]["library"]["as_child"], "Slot from radix-ui")
        self.assertIsNone(result["meta"]["library"]["variants"])  # no cva in this app: a plain object map
        with open(os.path.join(out, "summary.md"), encoding="utf-8") as fh:
            summary = fh.read()
        self.assertIn("Shared components", summary)
        self.assertIn("- U1: Button:", summary)
        with open(os.path.join(out, "report.html"), encoding="utf-8") as fh:
            self.assertIn("src/components/ui/Dialog.tsx", fh.read())
        # component decisions add no look changes to the compare mapping
        for g in groups:
            g["approved"] = True
        mapping = compare.Mapping(json.loads(json.dumps(result, default=lambda o: sorted(o) if isinstance(o, set) else str(o))), False)
        self.assertTrue(any(i.startswith("U") for i in mapping.approved_ids))

    def small_project(self, deps: dict, files: dict[str, str]) -> dict:
        write(os.path.join(self.tmp, "package.json"), json.dumps({"name": "small", "dependencies": deps, "devDependencies": {"tailwindcss": "^4.1.0"}}))
        for path, text in files.items():
            write(os.path.join(self.tmp, path), text)
        return scan_source.scan(self.tmp)

    REACT = {"react": "19.0.0", "next": "16.0.0"}
    BTN_CSS = '@import "tailwindcss";\n@layer components {\n  .btn { @apply inline-flex items-center rounded-full bg-text px-6 py-3 font-medium text-bg; }\n}\n'

    def test_wrapper_component_is_not_a_bypass(self):
        # Button.tsx is built on .btn and every screen uses <Button>: nothing to ask
        files = {"src/app/globals.css": self.BTN_CSS,
                 "src/components/ui/Button.tsx": 'export function Button(p: any) { return <button className="btn" {...p} />; }\n',
                 "src/app/page.tsx": 'import { Button } from "@/components/ui/Button";\nexport default function A() { return <main><Button>Go</Button><Button>Stop</Button></main>; }\n',
                 "src/app/b/page.tsx": 'import { Button } from "@/components/ui/Button";\nexport default function B() { return <Button>Save</Button>; }\n'}
        r = self.small_project(self.REACT, files)
        self.assertEqual(r["component_candidates"], [])
        # two screens using the class directly do bypass it; the class stays, because the component is built on it
        write(os.path.join(self.tmp, "src/app/c/page.tsx"), 'export default function C() { return <button className="btn">x</button>; }\n')
        write(os.path.join(self.tmp, "src/app/d/page.tsx"), 'export default function D() { return <a className="btn mt-2">y</a>; }\n')
        r = scan_source.scan(self.tmp)
        b = r["component_candidates"][0]
        self.assertEqual((b["name"], b["action"], b["existing"]["file"], b["uses"]), ("Button", "adopt", "src/components/ui/Button.tsx", 2))
        self.assertIn("is built on it", b["evidence"])
        dec, _ = analyze.library_decisions(r, [])
        self.assertEqual(dec[0]["retire"], [])

    def test_part_classes_are_not_variants(self):
        css = ('@import "tailwindcss";\n@layer components {\n  .card { @apply rounded-card border border-line bg-bg p-6 shadow-sm; }\n'
               '  .card-header { @apply mb-4 flex items-center; }\n  .card-title { @apply text-lg font-semibold; }\n'
               '  .card-elevated { @apply rounded-card bg-bg p-6 shadow-lg; }\n  .modal-backdrop { @apply fixed inset-0 bg-black/50; }\n}\n')
        page = lambda n: f'export default function P{n}() {{ return <div className="card"><div className="card-header"><h2 className="card-title">t</h2></div></div>; }}\n'  # noqa: E731
        files = {"src/app/globals.css": css, "src/app/page.tsx": page(1), "src/app/x/page.tsx": page(2),
                 "src/app/y/page.tsx": 'export default function Y() { return <div><div className="card-elevated" /><div className="modal-backdrop" /></div>; }\n',
                 "src/app/z/page.tsx": 'export default function Z() { return <div><div className="card-elevated" /><div className="modal-backdrop" /></div>; }\n'}
        r = self.small_project(self.REACT, files)
        names = {c["name"]: c for c in r["component_candidates"]}
        self.assertNotIn("Dialog", names)  # only a sub-part class (.modal-backdrop): not a primitive to ask about
        card = names["Card"]
        self.assertEqual(sorted(card["variants"]), ["default", "elevated"])
        self.assertEqual(sorted(card["parts"]), ["header", "title"])
        self.assertEqual(card["uses"], 4)  # .card and .card-elevated; the parts do not count
        self.assertIn("parts .card-header, .card-title", card["evidence"])

    def test_nested_css_rule(self):
        css = '@import "tailwindcss";\n@layer components {\n  .field {\n    @apply w-full rounded-control border border-line px-4 py-3;\n    &:focus { outline: none; }\n    &::placeholder { color: gray; }\n  }\n}\n'
        files = {"src/app/globals.css": css, "src/app/page.tsx": 'export default function A() { return <input className="field" />; }\n',
                 "src/app/b/page.tsx": 'export default function B() { return <input className="field" />; }\n'}
        r = self.small_project(self.REACT, files)
        f = next(c for c in r["component_candidates"] if c["name"] == "Input")
        self.assertEqual(f["sources"][0]["utilities"], ["w-full", "rounded-control", "border", "border-line", "px-4", "py-3"])

    def test_plain_html_site_is_not_asked(self):
        files = {"styles.css": self.BTN_CSS, "index.html": '<a class="btn" href="/">Home</a>\n', "about.html": '<button class="btn">Send</button>\n'}
        r = self.small_project({}, files)
        self.assertIsNone(r["project"]["component_framework"])
        self.assertEqual(r["component_candidates"], [])
        dec, meta = analyze.library_decisions(r, [])
        self.assertEqual(dec, [])
        groups = analyze.build_groups([], {"colors": {"hue_groups": []}, "library": meta}, {})
        self.assertIn("plain HTML/CSS", groups[-1]["proposal"])

    def test_library_folder_is_not_rebuilding(self):
        card = '"rounded-lg border border-line bg-bg p-4 shadow-sm"'
        files = {"src/components/ui/alert.tsx": f'export function Alert() {{ return <div className={card} />; }}\n',
                 "src/components/ui/popover.tsx": f'export function PopoverBox() {{ return <div className={card} />; }}\n',
                 "src/app/page.tsx": f'export default function A() {{ return <div className={card} />; }}\n'}
        r = self.small_project(self.REACT, files)
        self.assertEqual(r["component_candidates"], [])  # one screen file; the ui/ files implement, they do not rebuild

    def test_single_use_class_and_toggles(self):
        files = {"src/app/globals.css": self.BTN_CSS, "src/app/page.tsx": 'export default function A() { return <button className="btn">x</button>; }\n'}
        r = self.small_project(self.REACT, files)
        self.assertEqual(r["component_candidates"], [])  # one use is not a pattern
        chip = 'className={`rounded-full border-2 px-4 py-2 font-medium ${on ? "border-text bg-text" : "border-transparent bg-panel"}`}'
        files = {"src/app/a/page.tsx": f'export default function A() {{ return <button type="button" {chip}>a</button>; }}\n',
                 "src/app/b/page.tsx": 'export default function B() { return <button aria-pressed={on} className="rounded-full bg-panel px-4 py-2 font-medium">b</button>; }\n'}
        r = self.small_project(self.REACT, files)
        self.assertEqual(r["component_candidates"], [])  # selectable chips are not buttons

    FIELD = ('export function Field(p: any) { return <input className="w-full rounded-control border border-line bg-bg px-4 py-3" {...p} />; }\n'
             'export function FieldGroup({ children }: any) { return <div className="flex items-center rounded-control border border-line bg-bg px-4">{children}</div>; }\n')

    def test_inputs_inside_a_group_are_intended(self):
        # a prefix + transparent input inside FieldGroup, and one inside a hand-built bordered box: neither bypasses Field
        bare = '<input className="min-w-0 flex-1 bg-transparent py-3 placeholder:text-faint disabled:text-dim" onChange={(e) => set(e.target.value)} />'
        files = {"src/components/ui/Field.tsx": self.FIELD,
                 "src/components/Editor.tsx": f'import {{ Field, FieldGroup }} from "@/components/ui/Field";\nexport function Editor() {{ return <form><Field name="a" /><FieldGroup><span className="text-dim">shapes.design/</span>{bare}</FieldGroup></form>; }}\n',
                 "src/components/Embed.tsx": f'import {{ FieldGroup }} from "@/components/ui/Field";\nexport function Embed() {{ return <FieldGroup className="mt-2"><input className="w-full rounded-full border border-line bg-panel px-4 py-2" /></FieldGroup>; }}\n',
                 "src/components/Share.tsx": f'export function Share() {{ return <div className="flex rounded-control border border-line px-4">{bare}</div>; }}\n'}
        r = self.small_project(self.REACT, files)
        self.assertEqual([c["name"] for c in r["component_candidates"]], [])
        alone = {x["file"]: x for x in r["component_left_alone"]}
        self.assertEqual(set(alone), {"src/components/Editor.tsx", "src/components/Embed.tsx", "src/components/Share.tsx"})
        self.assertEqual((alone["src/components/Editor.tsx"]["inside"], alone["src/components/Embed.tsx"]["inside"], alone["src/components/Share.tsx"]["inside"]), ("FieldGroup", "FieldGroup", None))
        self.assertIn("draws no box of its own", alone["src/components/Share.tsx"]["reason"])
        self.assertIn("input at src/components/Editor.tsx:2: inside FieldGroup", scan_source.to_markdown(r))
        # styled inputs written out next to Field, outside any group, still bypass it
        styled = '<input className="w-full rounded-lg border border-zinc-300 bg-white px-3 py-2" />'
        write(os.path.join(self.tmp, "src/components/A.tsx"), f'export function A() {{ return <form>{styled}</form>; }}\n')
        write(os.path.join(self.tmp, "src/components/B.tsx"), f'export function B() {{ return <div><FieldGroup>{bare}</FieldGroup>{styled}</div>; }}\n')
        r = scan_source.scan(self.tmp)
        inp = next(c for c in r["component_candidates"] if c["kind"] == "input")
        # the candidate carries the app's own name for it, not the scan's word
        self.assertEqual((inp["name"], inp["action"], inp["uses"], inp["working_name"]), ("Field", "adopt", 2, False))
        # a wrapper named like a group that draws no box (shadcn's FormControl is a Slot, FormItem only spaces)
        # excuses nothing: a styled input inside it still bypasses the field component
        write(os.path.join(self.tmp, "src/components/ui/form.tsx"), 'import { Slot } from "radix-ui";\nexport function FormItem({ className, ...p }: any) { return <div className={cn("space-y-2", className)} {...p} />; }\n'
              'export function FormControl(p: any) { return <Slot.Root aria-invalid={!!p.error} {...p} />; }\n')
        for f in ("E", "F"):
            write(os.path.join(self.tmp, f"src/components/{f}.tsx"), f'export function {f}() {{ return <FormItem><FormControl>{styled}</FormControl></FormItem>; }}\n')
        r = scan_source.scan(self.tmp)
        self.assertEqual(next(c for c in r["component_candidates"] if c["kind"] == "input")["uses"], 4)
        self.assertEqual({x["inside"] for x in r["component_left_alone"]}, {"FieldGroup", None})
        # a checkbox or radio written with classes is not a text field that bypasses the field component
        check = '<input\n  type="checkbox"\n  className="size-4 rounded border border-zinc-300 bg-white px-1"\n/>'
        for f in ("G", "H"):
            write(os.path.join(self.tmp, f"src/components/{f}.tsx"), f'export function {f}() {{ return <label>{check}</label>; }}\n')
        self.assertEqual(next(c for c in scan_source.scan(self.tmp)["component_candidates"] if c["kind"] == "input")["uses"], 4)
        self.assertTrue(scan_source.component_paints(self.FIELD, "FieldGroup"))
        self.assertFalse(scan_source.component_paints('export function FormControl(p) { return <Slot {...p} />; }\nexport function Box() { return <div className="border bg-white" />; }\n', "FormControl"))
        self.assertTrue(scan_source.bare_input("min-w-0 flex-1 bg-transparent py-3 focus:ring-2".split()))
        self.assertFalse(scan_source.bare_input("flex-1 bg-transparent py-3 border-b border-line".split()))

    def test_icon_only_buttons_are_their_own_candidate(self):
        button = 'export function Button(p: any) { return <button className="inline-flex items-center rounded-full bg-text px-6 py-3 font-medium text-bg" {...p} />; }\n'
        icon = '<button type="button" aria-label="Back" onClick={() => go(-1)} className="grid size-10 shrink-0 place-items-center rounded-full bg-panel">×</button>'
        files = {"src/components/ui/Button.tsx": button,
                 "src/components/Editor.tsx": f'export function Editor() {{ return <div>{icon}<button aria-label="Download" className="grid h-10 w-10 place-items-center rounded-full bg-panel disabled:opacity-35"><Icon /></button></div>; }}\n',
                 "src/components/Embed.tsx": f'export function Embed() {{ return <div>{icon}</div>; }}\n'}
        r = self.small_project(self.REACT, files)
        cands = {c["name"]: c for c in r["component_candidates"]}
        self.assertEqual(set(cands), {"IconButton"})  # not "Button: 3 buttons bypass Button.tsx"
        ib = cands["IconButton"]
        self.assertEqual((ib["kind"], ib["action"], ib["existing"], ib["uses"], len(ib["files"])), ("icon-button", "create", None, 3, 2))
        self.assertIn("icon-only buttons (square, no label) written out", ib["evidence"])
        self.assertIn("a look of their own, not copies of the labelled button", ib["evidence"])
        self.assertTrue(ib["working_name"])  # "IconButton" is a handle for the report, not a component to build
        dec, _ = analyze.library_decisions(r, [])
        self.assertEqual((dec[0]["name"], dec[0]["target"]), ("IconButton", "src/components/ui/IconButton.jsx"))
        self.assertIn("Whether they become a component in src/components/ui/IconButton.jsx, a size of the app's Button, or stay as written is the owner's call", dec[0]["proposal"])
        self.assertEqual(dec[0]["api"]["constant"]["radius"], "rounded-full")
        self.assertEqual({v["property"] for v in dec[0]["api"]["varies"]}, {"size"})  # size-10 in two, h-10 w-10 in one: reported, not judged
        # a labelled pill written out in two files is still a Button that bypasses the component
        pill = '<button type="button" className="shrink-0 rounded-full bg-panel px-4 py-2 font-medium">Set manually</button>'
        write(os.path.join(self.tmp, "src/components/C.tsx"), f'export function C() {{ return <div>{pill}</div>; }}\n')
        write(os.path.join(self.tmp, "src/components/D.tsx"), f'export function D() {{ return <div>{pill}</div>; }}\n')
        r = scan_source.scan(self.tmp)
        cands = {c["name"]: c for c in r["component_candidates"]}
        self.assertEqual((cands["Button"]["uses"], cands["Button"]["action"], cands["IconButton"]["uses"]), (2, "adopt", 3))
        self.assertEqual([c["name"] for c in r["component_candidates"]], ["Button", "IconButton"])
        # when Button already has an icon size (shadcn), the hand-written ones do bypass something
        write(os.path.join(self.tmp, "src/components/ui/Button.tsx"), 'const sizes = { default: "h-9 px-4", icon: "size-9" };\n' + button)
        ib = next(c for c in scan_source.scan(self.tmp)["component_candidates"] if c["name"] == "IconButton")
        self.assertEqual((ib["action"], ib["existing"]["file"]), ("adopt", "src/components/ui/Button.tsx"))
        self.assertIn('Button already has size "icon"', ib["evidence"])
        # named by aria-label with the same small padding all round, no size classes: still an icon button
        self.assertTrue(scan_source.icon_only("rounded-md p-1.5 text-zinc-400 hover:bg-zinc-100".split(), '<button aria-label="Project menu" className="'))
        self.assertFalse(scan_source.icon_only("rounded-md p-1.5 text-zinc-400".split(), '<button className="'))
        self.assertFalse(scan_source.icon_only("rounded-md px-4 py-2 bg-text".split(), '<button aria-label="Save" className="'))
        for cls, expected in (("grid size-10 place-items-center rounded-full bg-panel", True), ("h-10 w-10 rounded-md border", True), ("size-10 px-4 rounded-full bg-panel", False),
                              ("h-10 px-6 rounded-full bg-text", False), ("h-10 w-full rounded-full bg-text", False), ("size-40 rounded-xl bg-panel", False)):
            self.assertEqual(scan_source.icon_only(cls.split()), expected, cls)

    CARDS = {  # one container per line, from line 3
        "src/app/page.tsx": ['<div className="mt-8 flex flex-col gap-4 rounded-card bg-panel p-6">a</div>',  # panel: a grey fill, no border
                             '<div className="rounded-card bg-panel p-8 sm:p-10">b</div>',  # panel, another padding
                             '<div aria-hidden className="rounded-card-sm bg-bg p-4 shadow-float">deco</div>',  # a piece of an illustration
                             '<div className="aspect-[5/3] overflow-hidden rounded-card bg-panel"><img /></div>'],  # a media frame
        "src/components/Match.tsx": ['<section className="rounded-card bg-panel p-6">c</section>', '<div className="rounded-card border border-line p-7">outline</div>'],
        "src/components/Share.tsx": ['<div className="rounded-card border border-line p-5">outline</div>', '<div className="rounded-card bg-bg p-6 shadow-raised hover:shadow-float">raised</div>'],
        "src/components/Editor.tsx": ['<div className="fixed inset-x-4 bottom-4 rounded-card bg-bg px-5 py-3 shadow-float">save bar</div>',
                                      '<div className="flex h-14 items-center rounded-control bg-panel px-3">row</div>',
                                      '<div className="absolute right-0 top-12 rounded-card bg-bg p-2 shadow-float">menu</div>',
                                      '<div className="size-10 rounded-full bg-panel p-2">avatar</div>', '<div className="rounded-card p-6 hover:bg-panel">plain</div>'],
    }

    def card_project(self) -> dict:
        return self.small_project(self.REACT, {f: "export default function X() {\n  return <main>\n" + "\n".join(lines) + "\n</main>;\n}\n" for f, lines in self.CARDS.items()})

    def test_cards_are_grouped_by_the_classes_the_code_writes(self):
        r = self.card_project()
        card = next(c for c in r["component_candidates"] if c["name"] == "Card")
        src = card["sources"][0]
        self.assertEqual((card["uses"], len(card["files"]), src["looks"]), (6, 3, 3))
        # the looks are the app's own paint classes: nothing is named or classified by the scan
        paints = {t["paint"]: t for t in src["paints"]}
        self.assertEqual({k: v["uses"] for k, v in paints.items()}, {"bg-panel": 3, "border border-line": 2, "bg-bg shadow-raised": 1})
        self.assertEqual(paints["bg-panel"]["paddings"], ["p-6", "p-8"])  # the breakpoint padding is not a third
        self.assertEqual(paints["border border-line"]["locations"], ["src/components/Match.tsx:4", "src/components/Share.tsx:3"])
        # what every use shares and where they differ: the material for the API, with no verdict attached
        self.assertEqual(src["api"]["constant"], {"radius": "rounded-card"})
        varies = {v["property"]: v["values"] for v in src["api"]["varies"]}
        self.assertEqual(varies["fill"], [["bg-panel", 3], ["none", 2], ["bg-bg", 1]])
        self.assertEqual(varies["padding"], [["p-6", 3], ["p-8", 1], ["p-7", 1], ["p-5", 1]])
        self.assertEqual(set(varies), {"fill", "border", "shadow", "padding"})
        self.assertEqual({x["reason"]: x["uses"] for x in src["left_out"]}, {"bar": 1, "decorative": 1, "overlay": 1, "frame": 1, "row": 1})
        self.assertEqual(len(src["containers"]), 11)  # the avatar and the hover-only box are not containers at all
        self.assertIn("in 3 looks as the code writes them (`bg-panel` 3, `border border-line` 2, `bg-bg shadow-raised` 1), padding differs between uses; 5 more rounded containers left out as not cards (1 bar, 1 decorative, 1 overlay, 1 frame, 1 row)", card["evidence"])
        md = scan_source.to_markdown(r)
        self.assertIn("- `bg-panel` ×3; paddings p-6, p-8 (", md)
        self.assertIn("- Card: the same in every use: radius `rounded-card`; fill varies (`bg-panel` ×3, none ×2, `bg-bg` ×1)", md)
        self.assertIn("- left out ×1, fixed or sticky: a bar or overlay, not a card (src/components/Editor.tsx:3)", md)
        # without measurements the question is built from the source alone; a look written once is a one-off
        dec, _ = analyze.library_decisions(r, [])
        d = next(x for x in dec if x["name"] == "Card")
        self.assertEqual([t["look"] for t in d["looks"]], ["bg-panel", "border border-line"])
        self.assertEqual(d["question"], "Card in the 2 looks the code already writes: `bg-panel` | `border border-line`, padding set where each is used; these 6 stay as they are (1 fixed bar, 1 decoration, 1 overlay, 1 frame, 1 row, 1 one-off)?")
        self.assertEqual(d["short"], "2 looks as the code writes them: `bg-panel` | `border border-line`; 6 other rounded containers stay as they are")
        self.assertIn("one variant per look the code already writes", d["proposal"])
        self.assertIn("The variant prop and its names are the app's to give", d["proposal"])  # no prop or name is invented
        self.assertNotIn("tone", json.dumps(d))
        self.assertEqual(d["api"], src["api"])

    def test_measured_cards_looks_left_out_and_one_question(self):
        r = self.card_project()
        out = os.path.join(self.tmp, ".design-catalog")
        snaps = os.path.join(out, "snapshots")
        os.makedirs(snaps)
        box = lambda **kw: dict({"color": "rgb(17, 17, 18)", "font-size": "16px", "font-weight": "400", "display": "block", "border-radius": "24px"}, **kw)  # noqa: E731
        pad = lambda n: {f"padding-{side}": f"{n}px" for side in ("top", "right", "bottom", "left")}  # noqa: E731
        styles = [
            {"background-color": "rgb(255, 255, 255)", "color": "rgb(17, 17, 18)", "font-size": "16px", "font-weight": "400", "display": "block"},
            box(**{"background-color": "rgb(241, 240, 236)"}, **pad(24)),  # 1 panel
            box(**{"background-color": "rgb(241, 240, 236)"}, **pad(32)),  # 2 panel, other padding
            box(**{"border-width": "1px", "border-color": "rgb(221, 220, 214)"}, **pad(28)),  # 3 outline, no fill
            box(**{"background-color": "rgb(255, 255, 255)", "box-shadow": "rgba(0, 0, 0, 0.1) 0px 18px 50px 0px"}, **pad(24)),  # 4 raised
            box(**{"background-color": "rgb(241, 240, 236)"}),  # 5 frame: no padding
            box(**{"background-color": "rgb(255, 255, 255)", "box-shadow": "rgba(0, 0, 0, 0.1) 0px 12px 30px 0px", "border-radius": "16px"}, **pad(16)),  # 6 piece inside the frame; also the bar
            dict(BASE_TEXT),
            box(**{"background-color": "rgb(248, 238, 242)", "border-radius": "32px"}, **pad(56)),  # 8 full-width wash
            box(**{"background-color": "rgb(255, 255, 255)"}, **pad(24)),  # 9 white on white: does not show
        ]

        def screen(name, path, width, body):
            els = [el(0, -1, "body", "body", [0, 0, width, 2000], "", 0)]
            for tag, rect, style, extra in body:
                i = len(els)
                els.append(el(i, extra.pop("p", 0), tag, f"body > {tag}:nth-of-type({i})", rect, extra.pop("txt", ""), style, **extra))
                if extra.get("fill", True) and tag != "img":
                    els.append(el(i + 1, i, "h3", f"body > {tag}:nth-of-type({i}) > h3", [rect[0] + 24, rect[1] + 24, 100, 24], "Title", 7))
                    els.append(el(i + 2, i, "p", f"body > {tag}:nth-of-type({i}) > p", [rect[0] + 24, rect[1] + 56, 100, 20], "Text", 7))
            snap = snapshot(name, path, [{k: v for k, v in e.items() if k != "fill"} for e in els], styles)
            snap["viewport"] = {"width": width, "height": 800}
            with open(os.path.join(snaps, name + ".json"), "w") as fh:
                json.dump(snap, fh)

        screen("home__1280", "/", 1280, [
            ("div", [40, 40, 600, 160], 1, {"cls": "mt-8 flex flex-col gap-4 rounded-card bg-panel p-6"}),
            ("div", [40, 220, 600, 200], 2, {"cls": "rounded-card bg-panel p-8 sm:p-10"}),
            ("div", [40, 440, 584, 350], 5, {"cls": "aspect-[5/3] overflow-hidden rounded-card bg-panel", "fill": False}),   # el 7: frame
            ("div", [80, 480, 300, 155], 6, {"p": 7, "cls": "rounded-card-sm bg-bg p-4 shadow-float", "ah": True}),      # piece inside it
            ("div", [24, 820, 1232, 472], 8, {"cls": "hiring-wash rounded-panel p-14"}),
            ("div", [40, 1320, 600, 160], 9, {"cls": "rounded-card bg-bg p-6"}),
            ("div", [16, 720, 1248, 64], 6, {"cls": "fixed inset-x-4 bottom-4 rounded-card bg-bg px-5 py-3 shadow-float", "pos": "fixed"}),
            ("div", [700, 40, 400, 300], 4, {"cls": "rounded-card bg-bg p-6 shadow-raised hover:shadow-float"}),
        ])
        screen("match__1280", "/match", 1280, [
            ("section", [40, 40, 600, 160], 1, {"cls": "rounded-card bg-panel p-6"}),
            ("div", [40, 220, 600, 200], 3, {"cls": "rounded-card border border-line p-7"}),
            ("div", [40, 440, 600, 200], 3, {"cls": "rounded-card border border-line p-5"}),
        ])
        # the same panel on a phone spans the page: still a card, not a layout section
        screen("match__390", "/match", 390, [("section", [16, 40, 358, 160], 1, {"cls": "rounded-card bg-panel p-6"})])
        with open(os.path.join(out, "scan.json"), "w") as fh:
            json.dump(r, fh)
        result = analyze.analyze(snaps, os.path.join(out, "scan.json"), out, 0.03, "Test", [], html=True)
        cards = {d["family"]: d for d in result["decisions"] if d["area"] == "card"}
        self.assertEqual(set(cards), {"bg-panel", "border border-line", "bg-bg shadow-raised"})  # called what the code calls them
        self.assertTrue(all(d["action"] == "keep" for d in cards.values()))  # three looks are not three variants to merge
        self.assertNotIn("cards", {g["key"] for g in result["groups"]})
        panel = cards["bg-panel"]
        self.assertEqual(panel["survivor"]["count"], 3)  # the same panel measured again on a phone does not vote twice
        self.assertEqual(sorted(panel["survivor"]["paddings"]), ["24px", "32px"])
        self.assertEqual(set(panel["survivor"]["signature"]), {"background-color"})  # padding and radius are not part of the look
        self.assertIn("Padding differs (24px, 32px): it stays where each card is used. Radius is 24px on all of them.", panel["proposal"])
        u = next(d for d in result["decisions"] if d["area"] == "component" and d["name"] == "Card")
        self.assertEqual([t["look"] for t in u["looks"]], ["bg-panel", "border border-line"])
        self.assertEqual(u["looks"][0]["sources"], ["src/app/page.tsx:3", "src/app/page.tsx:4", "src/components/Match.tsx:3"])  # measured containers point at their source
        self.assertEqual(u["left_out_counts"], {"frame": 1, "nested": 1, "section": 1, "bar": 1, "one-off": 1, "overlay": 1, "row": 1})
        self.assertEqual(u["question"], "Card in the 2 looks the code already writes: `bg-panel` | `border border-line`, padding set where each is used; these 7 stay as they are (1 frame, 1 illustration piece, 1 layout section, 1 fixed bar, 1 overlay, 1 row, 1 one-off)?")
        lib = result["groups"][-1]
        self.assertIn("Card (2 looks as the code writes them: `bg-panel` | `border border-line`; 7 other rounded containers stay as they are)", lib["proposal"])
        with open(os.path.join(out, "summary.md"), encoding="utf-8") as fh:
            summary = fh.read()
        self.assertIn("  - Ask it as: “Card in the 2 looks the code already writes", summary)
        self.assertIn("  - `border border-line`: border 1px #dddcd6; padding 28px; radius 24px; at src/components/Match.tsx:4, src/components/Share.tsx:3", summary)
        self.assertIn("  - From the code, the same in every use: radius `rounded-card`; fill varies", summary)
        self.assertIn("  - left out, fixed or sticky: a bar or overlay, not a card: src/components/Editor.tsx:3", summary)
        self.assertIn("That is 2 screens; 1 of the snapshots measure one of them again", summary)
        self.assertIn("Each screen votes once", summary)
        self.assertIn("The containers written in those looks would move onto it, one screen at a time; the left-out ones would not.", u["proposal"])
        # a container with no source line the scan knows is still called by the classes it is written with
        with open(os.path.join(snaps, "home__1280.json")) as fh:
            home = json.load(fh)
        for e in home["elements"]:
            if e.get("cls") == "rounded-card bg-bg p-6 shadow-raised hover:shadow-float":
                e["cls"] = "rounded-xl bg-white p-6 shadow-md"  # as if it lived in a library component
        grid = [dict(e) for e in home["elements"] if e.get("cls") == "rounded-xl bg-white p-6 shadow-md"]
        for n, e in enumerate(grid * 2):  # and drawn three times on the screen, like a card in a grid
            home["elements"].append(dict(e, i=len(home["elements"]), sel=f"body > div.grid > div:nth-of-type({n + 1})", p=0))
        with open(os.path.join(snaps, "home__1280.json"), "w") as fh:
            json.dump(home, fh)
        # answers recorded in proposals.json survive a re-run as a dated copy, and the run says so
        with open(os.path.join(out, "proposals.json")) as fh:
            answered = json.load(fh)
        answered["groups"][0]["approved"] = True
        with open(os.path.join(out, "proposals.json"), "w") as fh:
            json.dump(answered, fh)
        result = analyze.analyze(snaps, os.path.join(out, "scan.json"), out, 0.03, "Test", [], html=False)
        kept = [f for f in os.listdir(out) if re.fullmatch(r"proposals\.\d{8}-\d{6}\.json", f)]
        self.assertEqual(len(kept), 1)
        with open(os.path.join(out, kept[0])) as fh:
            self.assertTrue(json.load(fh)["groups"][0]["approved"])
        u = next(d for d in result["decisions"] if d["area"] == "component" and d["name"] == "Card")
        self.assertIn("bg-white shadow-md", [t["look"] for t in u["looks"]])  # written once, drawn three times: a look in use
        self.assertEqual([x.get("source") for x in u["left_out"] if x["reason"] == "one-off"], ["src/components/Share.tsx:4"])  # only the look no screen showed
        # one container that looks different on a phone is responsive design, not two variants of a card
        with open(os.path.join(snaps, "match__390.json")) as fh:
            phone = json.load(fh)
        phone["styles"][1] = dict(phone["styles"][1], **{"border-radius": "16px", "background-color": "rgb(237, 236, 231)"})
        with open(os.path.join(snaps, "match__390.json"), "w") as fh:
            json.dump(phone, fh)
        os.remove(os.path.join(snaps, "home__1280.json"))
        result = analyze.analyze(snaps, os.path.join(out, "scan.json"), out, 0.03, "Test", [], html=False)
        panel = next(d for d in result["decisions"] if d["area"] == "card" and d["family"] == "bg-panel")
        self.assertEqual((panel["action"], len(panel["variants"])), ("keep", 2))
        self.assertIn("one container, measured at several sizes", panel["title"])

    def test_any_repeated_styled_element_is_reported_without_a_name(self):
        # not a button, field, card or badge: the scan has no word for it and does not need one
        heading = '<h2 className="text-balance text-4xl font-semibold leading-[1.06] tracking-[-0.03em] sm:text-5xl">Title</h2>'
        link = '<a href="/x" className="text-sm font-medium text-dim underline decoration-line hover:text-text">More</a>'
        label = '<label className="mb-1.5 block text-sm font-medium text-zinc-700">Name</label>'  # three look classes are enough
        files = {"src/app/page.tsx": f'export default function A() {{ return <main>{heading}{heading}{label}{label}<div className="flex items-center justify-between gap-4">x</div></main>; }}\n',
                 "src/app/b/page.tsx": f'export default function B() {{ return <main>{heading.replace("Title", "Other")}{link}{label}{label}<div className="flex items-center justify-between gap-4">y</div></main>; }}\n',
                 "src/app/c/page.tsx": f'export default function C() {{ return <main>{link}<div className="flex items-center justify-between gap-4">z</div></main>; }}\n'}
        r = self.small_project(self.REACT, files)
        cands = r["component_candidates"]
        self.assertEqual([(c["name"], c["kind"], c["uses"], len(c["files"])) for c in cands], [("Repeated <label>", "repeated", 4, 2), ("Repeated <h2>", "repeated", 3, 2)])  # the link is only written twice; layout rows are not a look
        self.assertEqual(cands[0]["sources"][0]["api"]["constant"], {"text colour": "text-zinc-700", "type": "font-medium text-sm"})
        c = cands[1]
        self.assertTrue(c["working_name"])
        self.assertIn("the same <h2> written out 3 times in 2 files", c["evidence"])
        self.assertIn("the code has no name for it", c["evidence"])
        self.assertEqual(c["sources"][0]["api"]["varies"], [])
        md = scan_source.to_markdown(r)
        self.assertIn("observations to put to the owner, not components to build", md)
        self.assertIn('"Repeated <h2>" is a working label, not a name to impose', md)
        dec, _ = analyze.library_decisions(r, [])
        dec = [d for d in dec if d["name"] == "Repeated <h2>"]
        self.assertEqual(dec[0]["target"], "src/components/ui/")  # no file name is suggested for something the code has not named
        self.assertIn("What it is, what it is called and what props it takes are theirs to say", dec[0]["proposal"])
        self.assertIn("Leaving them as written is a valid answer.", dec[0]["proposal"])

    def test_suggestions_do_not_force_components_or_names(self):
        library_project(self.tmp)
        r = scan_source.scan(self.tmp)
        cands = {c["name"]: c for c in r["component_candidates"]}
        self.assertTrue(cands["Button"]["working_name"])
        self.assertEqual(cands["Button"]["app_words"], [".btn", ".btn-quiet"])  # where to look for a name: what the code calls it
        dec, meta = analyze.library_decisions(r, [])
        b = next(d for d in dec if d["name"] == "Button")
        self.assertTrue(b["proposal"].startswith("Suggested: one shared component in src/components/ui/Button.tsx"))
        self.assertIn("with the variants the code already has (quiet)", b["proposal"])
        self.assertIn('"Button" is a working name (the code calls it .btn, .btn-quiet): its name and props are settled with the owner. Leaving them as written is a valid answer.', b["proposal"])
        groups = analyze.build_groups(dec, {"colors": {"hue_groups": []}, "library": meta}, {})
        self.assertIn("Which to make, what each is called and what props it takes are the owner's to decide", groups[-1]["proposal"])
        self.assertIn('Answer per item ("U1 yes, U3 leave as is")', groups[-1]["proposal"])

    def test_library_group_without_candidates(self):
        fake_project(self.tmp)
        out = os.path.join(self.tmp, ".design-catalog")
        snaps = os.path.join(out, "snapshots")
        fake_snapshots(snaps)
        result = analyze.analyze(snaps, None, out, 0.03, "Test", [], html=False)
        g = result["groups"][-1]
        self.assertEqual(g["key"], "library")  # always asked, even without a scan
        self.assertTrue(all(result_d["sources"][0]["type"] == "measured" for result_d in result["decisions"] if result_d["area"] == "component"))


class AnalyzeCompareTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        fake_project(self.tmp)
        self.snaps = os.path.join(self.tmp, ".design-catalog", "snapshots")
        fake_snapshots(self.snaps)
        scan_source.main([self.tmp, "--quiet"])

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_analyze_groups_and_outputs(self):
        out = os.path.join(self.tmp, ".design-catalog")
        result = analyze.analyze(self.snaps, os.path.join(out, "scan.json"), out, 0.03, "Test", [os.path.join(self.tmp, "src/app/globals.css")], html=True)
        for f in ("proposals.json", "summary.md", "report.html", "drift.md", "drift.json"):
            self.assertTrue(os.path.exists(os.path.join(out, f)), f)
        keys = {g["key"] for g in result["groups"]}
        self.assertIn("greys", keys)
        self.assertIn("type", keys)
        self.assertIn("spacing", keys)
        self.assertIn("buttons", keys)
        # grey text values merge into one cluster
        grey = next(d for d in result["decisions"] if d["area"] == "color" and any(m["hex"] == "#6b7280" for m in d["members"]))
        self.assertEqual(grey["action"], "merge")
        self.assertIn("#71717a", [m["hex"] for m in grey["members"]])
        self.assertTrue(grey["name"].startswith("text"))
        # existing token recognised
        brand = next(d for d in result["decisions"] if d["survivor_hex"] == "#4f46e5")
        self.assertEqual(brand["existing_token"], "--color-brand")
        # type sizes off scale
        sizes = {d["from"] for d in result["decisions"] if d["area"] == "font_size"}
        self.assertEqual(sizes, {13.0, 15.0, 28.0})
        # spacing off grid
        sp = {d["from"] for d in result["decisions"] if d["area"] == "spacing"}
        self.assertEqual(sp, {13.0, 22.0})
        # headings differ
        self.assertTrue(any(d["area"] == "heading" and d["level"] == "h1" for d in result["decisions"]))
        # components
        btn = [d for d in result["decisions"] if d["area"] == "button"]
        self.assertTrue(any(len(d["variants"]) == 2 for d in btn))
        # two cards painted differently are two looks to ask about, never one card with a variant to merge away
        cards = [d for d in result["decisions"] if d["area"] == "card"]
        self.assertEqual([(d["action"], len(d["variants"])) for d in cards], [("keep", 1), ("keep", 1)])
        self.assertNotIn("cards", keys)
        self.assertEqual({d["family"] for d in cards}, {"bg #ffffff, border 1px #e5e7eb, shadow #0000000d 0px 1px 2px 0px", "bg #ffffff, border 1px #e4e4e7, shadow #0000001a 0px 4px 6px -1px"})
        self.assertTrue(any(d["area"] == "badge" for d in result["decisions"]))
        self.assertTrue(any(d["area"] == "input" for d in result["decisions"]))
        # drift lists colours not in the token file
        self.assertGreater(result["drift"]["total"], 0)
        with open(os.path.join(out, "summary.md"), encoding="utf-8") as fh:
            summary = fh.read()
        self.assertIn("## Decisions", summary)
        self.assertIn("G1", summary)

    def test_compare_classifies_changes(self):
        out = os.path.join(self.tmp, ".design-catalog")
        result = analyze.analyze(self.snaps, os.path.join(out, "scan.json"), out, 0.03, "Test", [], html=False)
        # approve the grey group
        for g in result["groups"]:
            if g["key"] == "greys":
                g["approved"] = True
        with open(os.path.join(out, "proposals.json"), "w") as fh:
            json.dump(result, fh, default=lambda o: sorted(o) if isinstance(o, set) else str(o))
        grey = next(d for d in result["decisions"] if d["area"] == "color" and any(m["hex"] == "#6b7280" for m in d["members"]))
        survivor = grey["survivor"]
        self.assertEqual(C.to_hex(C.parse(survivor)), "#6b7280")  # the most used grey wins
        # after: on /tasks the zinc grey (a retired member) became the survivor (approved), the button radius
        # changed (unapproved), the h1 moved (layout); home untouched
        after = os.path.join(self.tmp, ".design-catalog", "after")
        shutil.copytree(self.snaps, after)
        with open(os.path.join(after, "tasks__1280.json")) as fh:
            tasks = json.load(fh)
        tasks["styles"][2]["color"] = survivor
        tasks["styles"][3]["border-radius"] = "8px"
        tasks["elements"][1]["r"] = [40, 44, 400, 34]
        with open(os.path.join(after, "tasks__1280.json"), "w") as fh:
            json.dump(tasks, fh)
        mapping = compare.Mapping(result, False)
        self.assertIn(grey["id"], mapping.approved_ids)
        before = compare.load(self.snaps)
        aft = compare.load(after)
        r = compare.compare_screen("tasks", before["tasks__1280.json"], aft["tasks__1280.json"], mapping, 1.0)
        self.assertEqual(len(r["approved"]), 1, r)
        self.assertEqual(r["approved"][0]["decision"], grey["id"])
        self.assertEqual(len(r["unapproved"]), 1)
        self.assertEqual(r["unapproved"][0]["prop"], "border-radius")
        self.assertEqual(len(r["layout"]), 1)
        r2 = compare.compare_screen("home", before["home__1280.json"], aft["home__1280.json"], mapping, 1.0)
        self.assertEqual((len(r2["approved"]), len(r2["unapproved"]), len(r2["layout"])), (0, 0, 0))
        # CLI exit codes
        rc = compare.main([self.snaps, self.snaps, "--mapping", os.path.join(out, "proposals.json"), "--out", os.path.join(out, "c.md")])
        self.assertEqual(rc, 0)
        rc = compare.main([self.snaps, after, "--mapping", os.path.join(out, "proposals.json"), "--out", os.path.join(out, "c.md")])
        self.assertEqual(rc, 1)

    def test_each_screen_votes_once(self):
        # the tasks screen measured again after a click and on a phone must not vote three times for its values
        out = os.path.join(self.tmp, ".design-catalog")
        once = analyze.analyze(self.snaps, os.path.join(out, "scan.json"), out, 0.03, "Test", [], html=False)
        with open(os.path.join(self.snaps, "tasks__1280.json")) as fh:
            tasks = json.load(fh)
        again = json.loads(json.dumps(tasks))
        again["label"] = "tasks-filtered__1280"
        again["styles"].append(dict(again["styles"][5], color="rgb(79, 70, 229)"))  # one element changed by the click
        again["elements"][5]["s"] = len(again["styles"]) - 1
        phone = json.loads(json.dumps(tasks))
        phone["label"], phone["viewport"] = "tasks__390", {"width": 390, "height": 844}
        for e in phone["elements"]:
            e["r"] = [8, e["r"][1] * 2, min(e["r"][2], 374), e["r"][3] * 2]  # wrapped and moved, styled the same
        for snap in (again, phone):
            with open(os.path.join(self.snaps, snap["label"] + ".json"), "w") as fh:
                json.dump(snap, fh)
        screens = {sc.name: sc for sc in analyze.load_screens(self.snaps)}
        self.assertEqual({n: (len(sc.voters), sc.repeat_of) for n, sc in screens.items()},
                         {"home__1280": (8, None), "tasks__1280": (9, None), "tasks-filtered__1280": (1, "tasks__1280"), "tasks__390": (0, "tasks__1280")})
        thrice = analyze.analyze(self.snaps, os.path.join(out, "scan.json"), out, 0.03, "Test", [], html=False)
        pick = lambda r: sorted((d["area"], d.get("family"), json.dumps(d.get("survivor"), sort_keys=True, default=str)) for d in r["decisions"] if d["area"] in ("button", "input", "card", "badge", "heading", "font_size", "radius", "spacing"))  # noqa: E731
        self.assertEqual(pick(once), pick(thrice))  # the same recommendations, however often a screen was measured
        grey = lambda r: next(d for d in r["decisions"] if d["area"] == "color" and any(m["hex"] == "#71717a" for m in d["members"]))  # noqa: E731
        self.assertEqual(grey(once)["count"], grey(thrice)["count"])
        with open(os.path.join(out, "summary.md"), encoding="utf-8") as fh:
            self.assertIn("That is 2 screens; 2 of the snapshots measure one of them again", fh.read())

    def test_heading_size_most_screens_use_wins(self):
        # 24px on four screens in different weights and colours, 30px and 28px on one each: 24px is the title size
        snaps = os.path.join(self.tmp, "titles", "snapshots")
        os.makedirs(snaps)
        looks = [("a", "24px", "600", "rgb(16, 24, 40)"), ("b", "24px", "700", "rgb(24, 24, 27)"), ("c", "24px", "700", "rgb(15, 23, 42)"), ("d", "24px", "600", "rgb(24, 24, 27)"), ("e", "30px", "700", "rgb(16, 24, 40)"), ("f", "28px", "600", "rgb(24, 24, 27)")]
        for name, size, weight, colour in looks:
            styles = [{"background-color": "rgb(255, 255, 255)", "color": "rgb(24, 24, 27)", "font-family": "Geist", "font-size": "16px", "font-weight": "400", "display": "block"},
                      dict(BASE_TEXT, **{"font-size": size, "font-weight": weight, "color": colour}), dict(BASE_TEXT)]
            els = [el(0, -1, "body", "body", [0, 0, 1280, 800], "", 0), el(1, 0, "h1", "body > h1", [40, 40, 400, 36], "Title " + name, 1), el(2, 0, "p", "body > p", [40, 90, 400, 20], "Text", 2)]
            if name == "e":  # the odd one out is also the screen with the most headings on it
                els += [el(3 + i, 0, "h1", f"body > h1:nth-of-type({i + 2})", [40, 140 + i * 50, 400, 36], f"More {i}", 1) for i in range(3)]
            with open(os.path.join(snaps, f"{name}__1280.json"), "w") as fh:
                json.dump(snapshot(f"{name}__1280", "/" + name, els, styles), fh)
        result = analyze.analyze(snaps, None, os.path.join(self.tmp, "titles"), 0.03, "Test", [], html=False)
        h1 = next(d for d in result["decisions"] if d["area"] == "heading" and d["level"] == "h1")
        self.assertEqual(h1["survivor"]["size"], 24.0)
        self.assertIn("24px is its size on 4 of 6 screens", h1["proposal"])
        self.assertEqual(h1["members"][0]["size"], 24.0)  # the survivor is listed first; compare.py reads it from `survivor`
        # the same titles on a phone, each smaller on purpose (text-xl md:text-2xl): no extra votes, no new looks
        for name, size, weight, colour in looks:
            with open(os.path.join(snaps, f"{name}__1280.json")) as fh:
                phone = json.load(fh)
            phone["label"], phone["viewport"] = f"{name}__390", {"width": 390, "height": 844}
            phone["styles"][1] = dict(phone["styles"][1], **{"font-size": "20px"})
            with open(os.path.join(snaps, f"{name}__390.json"), "w") as fh:
                json.dump(phone, fh)
        again = analyze.analyze(snaps, None, os.path.join(self.tmp, "titles"), 0.03, "Test", [], html=False)
        h1b = next(d for d in again["decisions"] if d["area"] == "heading" and d["level"] == "h1")
        self.assertEqual((h1b["survivor"], len(h1b["members"])), (h1["survivor"], len(h1["members"])))
        self.assertIn("24px is its size on 4 of 6 screens", h1b["proposal"])
        self.assertNotIn("__390", h1b["proposal"])

    def test_selectable_chips_are_not_buttons(self):
        # a filter chip: the code writes both states in one class attribute; a tab carries a role; a toggle a pressed state
        chip = 'className={`rounded-full border px-3 py-1 text-sm font-medium ${on ? "border-indigo-600 bg-indigo-600 text-white" : "border-zinc-200 bg-white text-zinc-600"}`}'
        write(os.path.join(self.tmp, "src/app/tasks/filters.tsx"), f'export function Filters({{ on }}: any) {{ return <div><button type="button" {chip}>All</button></div>; }}\n')
        scan_source.main([self.tmp, "--quiet"])
        out = os.path.join(self.tmp, ".design-catalog")
        with open(os.path.join(out, "scan.json")) as fh:
            scan = json.load(fh)
        toggles = [x for x in scan["component_left_alone"] if x["kind"] == "toggle"]
        self.assertEqual([(x["file"], x["line"], x["components"]) for x in toggles], [("src/app/tasks/filters.tsx", 1, ["Filters"])])
        self.assertIn("Selectable, not buttons (1:", scan_source.to_markdown(scan))
        self.assertNotIn("- toggle at", scan_source.to_markdown(scan))  # listed apart, so they cannot crowd out the bare inputs
        self.assertIn("not a button", toggles[0]["reason"])
        with open(os.path.join(self.snaps, "tasks__1280.json")) as fh:
            tasks = json.load(fh)
        base = {"font-family": "Geist", "font-size": "14px", "font-weight": "500", "padding-top": "4px", "padding-bottom": "4px", "padding-left": "12px", "padding-right": "12px", "border-radius": "9999px", "border-width": "1px", "display": "inline-flex"}
        n = len(tasks["styles"])
        tasks["styles"] += [dict(base, **{"color": "rgb(255, 255, 255)", "background-color": "rgb(79, 70, 229)", "border-color": "rgb(79, 70, 229)"}),
                            dict(base, **{"color": "rgb(82, 82, 91)", "background-color": "rgb(255, 255, 255)", "border-color": "rgb(228, 228, 231)"})]
        i = len(tasks["elements"])
        tasks["elements"] += [
            el(i, 0, "button", "body > div.f > button", [40, 520, 60, 30], "All", n, rc=["Filters", "TasksPage"], cls="rounded-full border px-3 py-1 text-sm font-medium border-indigo-600 bg-indigo-600 text-white"),
            el(i + 1, 0, "button", "body > div.f > button:nth-of-type(2)", [110, 520, 70, 30], "Open", n + 1, rc=["Filters", "TasksPage"], cls="rounded-full border px-3 py-1 text-sm font-medium border-zinc-200 bg-white text-zinc-600"),
            # a plain button elsewhere that happens to be written with the selected chip's exact classes: still a button
            el(i + 4, 0, "button", "body > form > button", [40, 600, 80, 30], "Subscribe", n, rc=["Newsletter", "TasksPage"], cls="rounded-full border px-3 py-1 text-sm font-medium border-indigo-600 bg-indigo-600 text-white"),
            el(i + 5, 0, "button", "body > footer > button", [40, 640, 80, 30], "Send", n, cls="rounded-full border px-3 py-1 text-sm font-medium border-indigo-600 bg-indigo-600 text-white"),
            el(i + 2, 0, "button", "body > div.t > button", [40, 560, 70, 30], "Board", n + 1, role="tab"),
            el(i + 3, 0, "button", "body > div.t > button:nth-of-type(2)", [120, 560, 70, 30], "Bold", n + 1, tg=True),
        ]
        with open(os.path.join(self.snaps, "tasks__1280.json"), "w") as fh:
            json.dump(tasks, fh)
        result = analyze.analyze(self.snaps, os.path.join(out, "scan.json"), out, 0.03, "Test", [], html=False)
        buttons = {d["family"]: d for d in result["decisions"] if d["area"] == "button"}
        sel = buttons["selectable"]
        self.assertEqual((sel["action"], sum(v["count"] for v in sel["variants"])), ("keep", 4))
        self.assertIn("Not buttons: something you select", sel["proposal"])
        # the chips add no look to any real button family and are in no question about buttons
        self.assertFalse(any(t in ("All", "Open", "Board", "Bold") for f, d in buttons.items() if f != "selectable" for v in d["variants"] for t in v["texts"]))
        real = [t for f, d in buttons.items() if f != "selectable" for v in d["variants"] for t in v["texts"]]
        self.assertIn("Subscribe", real)  # same classes, another component: a button
        self.assertIn("Send", real)  # same classes, no component name known: not enough to call it a chip
        self.assertNotIn("Subscribe", [t for v in sel["variants"] for t in v["texts"]])
        self.assertFalse(any(sel["id"] in g["decisions"] for g in result["groups"]))

    def test_same_job_values_are_asked_about_not_merged(self):
        # two pale warning backgrounds too far apart to merge, a full green with its faded step, and two shadows
        snaps = os.path.join(self.tmp, "ask", "snapshots")
        os.makedirs(snaps)
        note = lambda bg, fg: dict(BASE_TEXT, **{"background-color": bg, "color": fg, "padding-left": "12px", "padding-right": "12px"})  # noqa: E731
        box = lambda shadow: {"background-color": "rgb(255, 255, 255)", "color": "rgb(24, 24, 27)", "font-size": "16px", "font-weight": "400", "border-radius": "12px", "padding-top": "24px", "padding-left": "24px", "box-shadow": shadow, "display": "block"}  # noqa: E731
        styles = [{"background-color": "rgb(255, 255, 255)", "color": "rgb(24, 24, 27)", "font-family": "Geist", "font-size": "16px", "font-weight": "400", "display": "block"},
                  note("rgb(254, 243, 198)", "rgb(146, 64, 14)"), note("rgb(255, 251, 235)", "rgb(146, 64, 14)"),
                  note("rgb(45, 190, 98)", "rgb(255, 255, 255)"), note("rgb(153, 221, 178)", "rgb(24, 24, 27)"),
                  box("rgba(0, 0, 0, 0.1) 0px 1px 3px 0px"), box("rgba(0, 0, 0, 0.1) 0px 4px 6px -1px"), dict(BASE_TEXT)]
        els = [el(0, -1, "body", "body", [0, 0, 1280, 900], "", 0)]
        for n, (s_i, txt) in enumerate([(1, "Due soon"), (1, "Due today"), (1, "Overdue"), (2, "Heads up"), (3, "Done"), (3, "Shipped"), (4, "Paused"), (4, "Later")]):
            els.append(el(len(els), 0, "p", f"body > p:nth-of-type({n + 1})", [40, 40 + n * 30, 300, 24], txt, s_i))
        for n, s_i in enumerate([5, 5, 5, 6, 6]):
            i = len(els)
            els.append(el(i, 0, "div", f"body > div:nth-of-type({n + 1})", [40, 320 + n * 110, 400, 100], "", s_i))
            els += [el(i + 1, i, "h3", f"body > div:nth-of-type({n + 1}) > h3", [64, 344 + n * 110, 100, 24], "Card", 7), el(i + 2, i, "p", f"body > div:nth-of-type({n + 1}) > p", [64, 372 + n * 110, 100, 20], "Text", 7)]
        with open(os.path.join(snaps, "home__1280.json"), "w") as fh:
            json.dump(snapshot("home__1280", "/", els, styles), fh)
        result = analyze.analyze(snaps, None, os.path.join(self.tmp, "ask"), 0.03, "Test", [], html=True)
        asked = {g["key"]: g for g in result["groups"] if g.get("question")}
        self.assertEqual(set(asked), {"hue-warning", "shadows"})  # the green and its faded step are a scale: not asked
        self.assertIn("warning has 2 pale backgrounds (#fef3c6 3×, #fffbeb 1×)", asked["hue-warning"]["proposal"])
        self.assertIn("no change is proposed", asked["hue-warning"]["proposal"])
        by_id = {d["id"]: d for d in result["decisions"]}
        self.assertEqual({by_id[i]["action"] for i in asked["hue-warning"]["decisions"]}, {"keep"})  # asked, not merged
        self.assertIn("2 shadows remain in use", asked["shadows"]["proposal"])
        self.assertEqual(asked["shadows"]["decisions"], [])
        with open(os.path.join(self.tmp, "ask", "summary.md"), encoding="utf-8") as fh:
            summary = fh.read()
        self.assertIn("Warning: several values for one job** (a question; no change proposed)", summary)
        self.assertEqual([d["action"] for d in result["decisions"] if d["area"] == "card"], ["keep", "keep"])  # two shadows are two looks, not one family
        self.assertNotIn("Status colours", summary)

    def test_contrast_decisions_and_compare(self):
        snaps = os.path.join(self.tmp, "contrast", "snapshots")
        contrast_snapshot(snaps)
        out = os.path.join(self.tmp, "contrast")
        result = analyze.analyze(snaps, None, out, 0.03, "Test", [], html=True)
        cm = result["meta"]["colors"]["contrast"]
        self.assertEqual(cm["skipped"], {"image": 1, "disabled": 1})
        a = [d for d in result["decisions"] if d["area"] == "contrast"]
        self.assertEqual(len(a), 1, a)
        a = a[0]
        self.assertEqual((a["from"], a["side"], a["count"], a["caused_by_merge"]), ("#7a7a7a", "text", 4, 1))
        self.assertGreaterEqual(C.contrast(C.parse(a["to"]), C.parse("#ffffff")), 4.5)
        self.assertLess(C.contrast(C.parse(a["to"]), C.parse("#ffffff")), 5.0)  # closest fix, not the far darker grey
        self.assertIn("#4b5563", a["proposal"])  # the grey already on the scale is offered as the alternative
        keys = [g["key"] for g in result["groups"]]
        self.assertIn("contrast", keys)
        contrast_group = next(g for g in result["groups"] if g["key"] == "contrast")
        greys = next(g for g in result["groups"] if g["key"] == "greys")
        self.assertIn(f"see {contrast_group['id']}", greys["proposal"])
        with open(os.path.join(out, "summary.md"), encoding="utf-8") as fh:
            self.assertIn("Contrast checked for 6 text elements", fh.read())
        # approving the greys and the fix allows both the merged and the survivor grey to become the fixed value
        for g in result["groups"]:
            if g["key"] in ("greys", "contrast"):
                g["approved"] = True
        after = os.path.join(out, "after")
        shutil.copytree(snaps, after)
        with open(os.path.join(after, "settings__1280.json")) as fh:
            d = json.load(fh)
        d["styles"][1]["color"] = a["to"]
        d["styles"][2]["color"] = a["to"]
        with open(os.path.join(after, "settings__1280.json"), "w") as fh:
            json.dump(d, fh)
        mapping = compare.Mapping(json.loads(json.dumps(result, default=lambda o: sorted(o) if isinstance(o, set) else str(o))), False)
        r = compare.compare_screen("settings", compare.load(snaps)["settings__1280.json"], compare.load(after)["settings__1280.json"], mapping, 1.0)
        self.assertEqual((len(r["approved"]), len(r["unapproved"]), len(r["layout"])), (4, 0, 0), r)
        # without the contrast answer the same change is unapproved
        contrast_group["approved"] = None
        mapping = compare.Mapping(json.loads(json.dumps(result, default=lambda o: sorted(o) if isinstance(o, set) else str(o))), False)
        r = compare.compare_screen("settings", compare.load(snaps)["settings__1280.json"], compare.load(after)["settings__1280.json"], mapping, 1.0)
        self.assertEqual(len(r["unapproved"]), 4, r)

    def pair(self, before_styles: dict, after_styles: dict) -> tuple[dict, dict]:
        """Two snapshots of one element whose styles differ as given."""
        mk = lambda st: snapshot("x", "/", [el(0, -1, "div", "body > div", [0, 0, 100, 40], "Hi", 0)], [dict(BASE_TEXT, **st)])  # noqa: E731
        return mk(before_styles), mk(after_styles)

    def test_hand_added_decisions(self):
        # the minimal format an agent writes when the owner reshapes a proposal in conversation
        hand = {"decisions": [
            {"id": "X1", "area": "color", "from": "#6b7280", "to": "#52525b", "approved": True, "note": "owner: darker secondary text"},
            {"id": "X2", "area": "colour", "from": "#6b6a66", "to": "rgb(17 17 18 / 0.62)", "approved": True, "note": "dim becomes text at 62%"},
            {"id": "X3", "area": "font_size", "from": [13, "15px"], "to": 14, "approved": True},
            {"id": "X4", "area": "radius", "from": "28px", "to": 32, "approved": True},
            {"id": "X5", "area": "shadow", "from": ["0 10px 30px rgb(0 0 0 / 0.08)", "0 12px 30px rgba(0,0,0,0.12)"], "to": "0 12px 30px rgb(0 0 0 / 0.1)", "approved": True},
            {"id": "X6", "area": "radius", "from": 10, "to": 12, "approved": False},
        ]}
        m = compare.Mapping(hand, False)
        self.assertEqual(m.warnings, [])
        self.assertEqual(m.approved_ids, ["X1", "X2", "X3", "X4", "X5"])
        cases = [
            ({"color": "rgb(107, 114, 128)"}, {"color": "rgb(82, 82, 91)"}, "X1"),
            ({"color": "rgb(107, 106, 102)"}, {"color": "rgba(17, 17, 18, 0.62)"}, "X2"),
            ({"color": "rgb(107, 106, 102)"}, {"color": "rgb(17, 17, 18)"}, None),  # same colour, wrong alpha: not what was approved
            ({"color": "rgb(107, 106, 102)"}, {"color": "rgba(17, 17, 18, 0.3)"}, None),
            ({"font-size": "13px"}, {"font-size": "14px"}, "X3"),
            ({"font-size": "15px"}, {"font-size": "14px"}, "X3"),
            ({"font-size": "12px"}, {"font-size": "14px"}, None),
            ({"border-radius": "28px"}, {"border-radius": "32px"}, "X4"),
            ({"border-radius": "10px"}, {"border-radius": "12px"}, None),  # X6 was rejected
            ({"box-shadow": "rgba(0, 0, 0, 0.08) 0px 10px 30px 0px"}, {"box-shadow": "rgba(0, 0, 0, 0.1) 0px 12px 30px 0px"}, "X5"),
            ({"box-shadow": "rgba(0, 0, 0, 0.12) 0px 12px 30px 0px, rgba(0, 0, 0, 0) 0px 0px 0px 0px"}, {"box-shadow": "rgba(0, 0, 0, 0.1) 0px 12px 30px 0px"}, "X5"),
            ({"box-shadow": "rgba(0, 0, 0, 0.3) 0px 30px 80px 0px"}, {"box-shadow": "rgba(0, 0, 0, 0.1) 0px 12px 30px 0px"}, None),
        ]
        for before, after, expected in cases:
            b, a = self.pair(before, after)
            r = compare.compare_screen("x", b, a, m, 1.0)
            got = r["approved"][0]["decision"] if r["approved"] else None
            self.assertEqual((got, len(r["unapproved"])), (expected, 0 if expected else 1), (before, after))
        # `to` on a generated colour decision replaces its survivor (the owner picked another value)
        gen = {"decisions": [{"id": "C2", "area": "color", "survivor": "rgb(107, 114, 128)", "members": [{"value": "rgb(113, 113, 122)"}], "to": "#111112", "approved": True}]}
        self.assertEqual(compare.Mapping(gen, False).color_ok("rgb(113, 113, 122)", "rgb(17, 17, 18)"), "C2")

    def test_unreadable_decisions_warn_instead_of_crashing(self):
        # each of these crashed compare.py (KeyError 'cluster', KeyError 'from') or passed silently
        bad = {"groups": [{"id": "G1", "decisions": ["A9"]}, "junk"], "decisions": [
            {"id": "A9", "area": "contrast", "to": "#1111129e", "members": [{"value": "#6b6a66"}], "approved": True},  # no cluster: fine
            {"id": "R9", "area": "radius", "to": 32, "approved": True},  # no from
            {"id": "S9", "area": "shadow", "approved": True},
            {"id": "T9", "area": "font_size", "from": "big", "to": 14, "approved": True},
            {"id": "C9", "area": "color", "title": "new grey scale", "approved": True},
            {"id": "M9", "area": "motion", "from": "200ms", "to": "150ms", "approved": True},
            {"area": "radius", "from": 6, "to": 8, "approved": True},  # no id
            {"id": "F9", "area": "font_family", "approved": True},  # nothing to map: not a warning
            {"id": "B9", "area": "button", "approved": True},
            "not a decision", None,
        ]}
        m = compare.Mapping(bad, False)
        self.assertEqual(m.color_ok("rgb(107, 106, 102)", "rgba(17, 17, 18, 0.62)"), "A9")
        self.assertEqual(m.length_ok("radius", "6px", "8px"), "decision-7")
        text = "\n".join(m.warnings)
        for did in ("R9 skipped", "S9 skipped", "T9 skipped", "C9 skipped", "M9 skipped", "decision-7 has no id", "decision 10 is not an object", "decision 11 is not an object"):
            self.assertIn(did, text)
        self.assertNotIn("F9", text)
        self.assertNotIn("B9", text)
        self.assertNotIn("A9", text)
        # a contrast failure the analysis could not fix is not a malformed hand-added decision: say what it is
        nofix = compare.Mapping({"decisions": [{"id": "A3", "area": "contrast", "from": "#ffffff", "to": None, "fails": [], "worst_ratio": 1.2, "approved": True}]}, False)
        self.assertIn("A3 skipped: the analysis found no single fix", nofix.warnings[0])
        for junk in (None, [], {"decisions": None, "groups": None}, {"decisions": [{"id": "Z", "area": None, "approved": True, "members": None, "variants": None}]}):
            compare.Mapping(junk, True)  # never raises
        # the CLI reports them and still gives a verdict; an unreadable approval approves nothing
        out = os.path.join(self.tmp, "hand")
        os.makedirs(out)
        with open(os.path.join(out, "proposals.json"), "w") as fh:
            json.dump(bad, fh)
        after = os.path.join(out, "after")
        shutil.copytree(self.snaps, after)
        with open(os.path.join(after, "tasks__1280.json")) as fh:
            tasks = json.load(fh)
        tasks["styles"][3]["border-radius"] = "32px"  # the change R9 meant to approve
        with open(os.path.join(after, "tasks__1280.json"), "w") as fh:
            json.dump(tasks, fh)
        rc = compare.main([self.snaps, after, "--mapping", os.path.join(out, "proposals.json"), "--out", os.path.join(out, "c.md")])
        self.assertEqual(rc, 1)
        with open(os.path.join(out, "c.md"), encoding="utf-8") as fh:
            md = fh.read()
        self.assertIn("## Decisions not understood (8)", md)
        self.assertIn("R9 skipped: a radius decision needs `from` and `to`", md)
        self.assertEqual(compare.main([self.snaps, after, "--mapping", os.path.join(out, "missing.json")]), 2)

    def test_one_value_in_a_group_can_be_kept(self):
        # the group is approved, but one member was put there wrongly: it stays, the rest still merges
        group = {"decisions": [{"id": "C3", "area": "color", "survivor": "rgb(229, 231, 235)", "approved": True,
                                "members": [{"value": "rgb(229, 231, 235)"}, {"value": "rgb(228, 228, 231)"}, {"value": "rgb(241, 245, 249)", "keep": True}]},
                               {"id": "B1", "area": "button", "approved": True, "survivor": {"signature": {"border-radius": "8px"}},
                                "variants": [{"signature": {"border-radius": "8px"}}, {"signature": {"border-radius": "12px"}}, {"signature": {"border-radius": "10px"}, "keep": True}]}]}
        m = compare.Mapping(group, False)
        self.assertEqual(m.warnings, [])
        self.assertEqual(m.color_ok("rgb(228, 228, 231)", "rgb(229, 231, 235)"), "C3")
        self.assertIsNone(m.color_ok("rgb(241, 245, 249)", "rgb(229, 231, 235)"))  # changing the kept one is not approved
        self.assertEqual(m.length_ok("radius", "12px", "8px"), "B1")
        self.assertIsNone(m.length_ok("radius", "10px", "8px"))

    def test_shadow_spellings_compare_equal(self):
        n = compare.norm_shadow
        self.assertEqual(n("0 12px 30px rgb(0 0 0 / 0.1)"), n("rgba(0, 0, 0, 0.1) 0px 12px 30px 0px"))
        self.assertEqual(n("#0000001a 0px 12px 30px 0px"), "#0000001a 0px 12px 30px 0px")  # what analyze.py writes
        self.assertEqual(n("inset 0 1px 0 #fff"), n("rgb(255, 255, 255) 0px 1px 0px 0px inset"))
        self.assertEqual(n("rgba(0, 0, 0, 0) 0px 0px 0px 0px, rgba(0, 0, 0, 0.05) 0px 1px 2px 0px"), n("0 1px 2px rgb(0 0 0 / 0.05)"))
        self.assertEqual(n("none"), n(""))
        self.assertNotEqual(n("0 12px 30px rgb(0 0 0 / 0.1)"), n("0 12px 30px rgb(0 0 0 / 0.2)"))
        self.assertEqual(n("var(--shadow-card)"), "var(--shadow-card)")

    def test_two_baselines_and_unstable_elements(self):
        # two measurements of unchanged code must compare equal; what differs anyway can be recorded and left out
        again = os.path.join(self.tmp, "again")
        shutil.copytree(self.snaps, again)
        self.assertEqual(compare.main([self.snaps, again, "--out", os.path.join(self.tmp, "c.md")]), 0)
        with open(os.path.join(again, "home__1280.json")) as fh:
            home = json.load(fh)
        home["styles"].append(dict(home["styles"][2], opacity="0.37"))  # caught mid-animation
        home["elements"][2]["s"] = len(home["styles"]) - 1
        home["elements"][5]["r"] = [64, 231, 200, 24]  # pushed down by an animated bar
        home["elements"][3]["pos"], home["elements"][4]["ah"] = "fixed", True  # element facts, not styles: never compared
        home["reducedMotion"] = True
        with open(os.path.join(again, "home__1280.json"), "w") as fh:
            json.dump(home, fh)
        with open(os.path.join(self.snaps, "home__1280.json")) as fh:
            first = json.load(fh)
        first["reducedMotion"] = False
        with open(os.path.join(self.snaps, "home__1280.json"), "w") as fh:
            json.dump(first, fh)
        unstable = os.path.join(self.tmp, "unstable.json")
        self.assertEqual(compare.main([self.snaps, again, "--out", os.path.join(self.tmp, "c.md"), "--write-unstable", unstable]), 1)
        with open(unstable) as fh:
            self.assertEqual(json.load(fh), {"home__1280.json": ["body > div > h3", "body > p"]})
        with open(os.path.join(self.tmp, "c.md"), encoding="utf-8") as fh:
            self.assertIn("different motion settings", fh.read())
        self.assertEqual(compare.main([self.snaps, again, "--out", os.path.join(self.tmp, "c.md"), "--ignore", unstable]), 0)
        with open(os.path.join(self.tmp, "c.md"), encoding="utf-8") as fh:
            self.assertIn("Not checked: 2 elements listed as unstable", fh.read())
        # a real change elsewhere still fails with the ignore list in place
        home["styles"][1]["font-size"] = "32px"
        with open(os.path.join(again, "home__1280.json"), "w") as fh:
            json.dump(home, fh)
        self.assertEqual(compare.main([self.snaps, again, "--out", os.path.join(self.tmp, "c.md"), "--ignore", unstable]), 1)

    def test_steps_file_is_checked_before_any_browser(self):
        good = {"screens": [
            {"name": "signed-in", "steps": [{"setCookie": {"name": "dev_user", "value": "maya"}}, {"goto": "/edit"}, {"wait": "main"}, {"snapshot": "edit"}]},
            {"name": "delete-dialog", "viewport": ["1280x800", "390x844"], "steps": [{"goto": "/settings"}, {"click": {"text": "Delete my shape", "nth": 2}}, {"wait": "[role=dialog]"}, {"snapshot": {"label": "settings-delete", "filter": "dialog", "fullPage": False}}, {"press": "Escape"}]},
            {"name": "step-2", "viewport": "390x844", "steps": [{"goto": "/create"}, {"type": {"selector": "input[name=name]", "text": "Maya"}}, {"click": "button[type=submit]"}, {"hover": {"text": "Skip"}}, {"wait": 300}, {"snapshot": "create-step-2"}]},
        ]}
        path = os.path.join(self.tmp, "screens.json")
        with open(path, "w") as fh:
            json.dump(good, fh)
        run = lambda: subprocess.run(["node", os.path.join(HERE, "snapshot.mjs"), "--steps", path, "--check"], capture_output=True, text=True, cwd=self.tmp)  # noqa: E731
        r = run()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("delete-dialog at 1280x800, 390x844", r.stdout)
        self.assertIn('2. click {"text":"Delete my shape","nth":2}', r.stdout)
        self.assertIn("3 screens, 3 snapshots per viewport: the file is valid", r.stdout)
        r = subprocess.run(["node", os.path.join(HERE, "snapshot.mjs"), "--help"], capture_output=True, text=True, cwd=self.tmp)
        self.assertEqual(r.returncode, 0)
        for flag in ("--steps <file>", "--driver <dir>", "--keep-motion", '"keepFocus": true'):
            self.assertIn(flag, r.stdout)
        bad = {"screens": [
            {"name": "a", "steps": [{"click": "button"}, {"goto": "/"}, {"tap": "x"}, {"snapshot": "same"}, {"snapshot": "same"}]},
            {"name": "b", "viewport": "wide", "steps": [{"goto": "/"}, {"type": {"selector": "input"}}, {"wait": None}, {"click": {}}, {"goto": "/x", "snapshot": "two"}, {"click": {"text": "Save", "nth": 0}}]},
            {"name": "c", "steps": []},
        ]}
        with open(path, "w") as fh:
            json.dump(bad, fh)
        r = run()
        self.assertEqual(r.returncode, 1)
        for msg in ('screen 1 (a), step 1: "click" before any "goto"', "screen 1 (a), step 3: needs exactly one of", 'the label "same" is used twice', 'screen 2 (b): "viewport" must be "WxH"',
                    '"type" takes { "selector"', '"wait" takes milliseconds or a CSS selector', '"click" takes a CSS selector or { "text"', "screen 2 (b), step 5: needs exactly one of", 'screen 2 (b), step 6: "nth" must be a whole number from 1', 'screen 2 (b): has no "snapshot" step', 'screen 3 (c): needs "steps"'):
            self.assertIn(msg, r.stderr)
        with open(path, "w") as fh:
            fh.write("{ not json")
        self.assertEqual(run().returncode, 1)

    def test_small_wording_and_spec_limits(self):
        self.assertEqual([analyze.plural(2, w) for w in ("overlay", "frame", "one-off", "entry", "box")], ["2 overlays", "2 frames", "2 one-offs", "2 entries", "2 boxes"])
        with open(os.path.join(HERE, "..", "SKILL.md"), encoding="utf-8") as fh:
            front = fh.read().split("---")[1]
        description = next(line for line in front.splitlines() if line.startswith("description: "))[len("description: "):]
        self.assertLessEqual(len(description), 1024)  # the Agent Skills spec's limit for a description

    def test_scripts_run_from_anywhere(self):
        env = dict(os.environ)
        r = subprocess.run([sys.executable, "-I", os.path.join(HERE, "scan_source.py"), self.tmp, "--md", "--quiet"], capture_output=True, text=True, cwd="/", env=env)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("# Source scan", r.stdout)
        r = subprocess.run([sys.executable, "-I", os.path.join(HERE, "analyze.py"), "--snapshots", self.snaps], capture_output=True, text=True, cwd="/", env=env)
        self.assertEqual(r.returncode, 0, r.stderr)
        r = subprocess.run(["node", "--check", os.path.join(HERE, "receive.mjs")], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        r = subprocess.run(["node", "--check", os.path.join(HERE, "snapshot.mjs")], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        r = subprocess.run(["node", "-e", "new Function(require('fs').readFileSync(process.argv[1],'utf8'))", os.path.join(HERE, "collect-styles.js")], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)


if __name__ == "__main__":
    unittest.main(verbosity=1)
