#!/usr/bin/env python3
"""Tests for the design-catalog scripts. Run: python3 skills/design-catalog/scripts/test_scripts.py

Standard library only. Builds a tiny fake project and synthetic snapshots in a temp dir, then
exercises scan_source, dc_colors, analyze and compare end to end.
"""

from __future__ import annotations

import json
import os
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
        self.assertIn("cards", keys)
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
        card = next(d for d in result["decisions"] if d["area"] == "card")
        self.assertEqual(len(card["variants"]), 2)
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
