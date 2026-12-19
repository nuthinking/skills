# Measuring the app

The design language is what the app renders, not what the source says. Vibe-coded source is the least reliable witness: the same colour appears as `text-gray-500`, `text-zinc-500` and `#6b7280`, and only the browser knows they are three values that look like one. So measurement comes first, from the running app, and the source scan explains where each value is written.

## 1. Start the app and list the screens

- Find how to run it: `package.json` scripts (`dev`), README, `.env.example`. Start the dev server (the dev build keeps React component names, which the snapshots use to point at source). Note the port it prints. Never run against production.
- Build the screen list from `scan_source.py` routes, the Product Map (`/product`) if the repo has one, and the navigation you see. Pick every distinct screen type, not every record: `/tasks` and `/tasks/101`, but not `/tasks/102` too. Include login, settings, empty and error states if they can be reached. Leave out pages the framework draws and the app did not style (Next's built-in 404, an error overlay): their fonts and paddings are not the app's and would become decisions. Six to fifteen screens is typical.
- Authenticated apps: use a test account from `.env` or ask for one; sign in once in the browser tool, then snapshot. With `snapshot.mjs`, pass `--storage-state` or `--cookie`, or sign in inside a steps file (below).
- Motion: measure with `prefers-reduced-motion: reduce` emulated, in the browser tool if it can and by default in `snapshot.mjs`. An animation caught halfway is a different opacity, radius or position on every run. Use the same setting for every measurement of the app; a snapshot records it (`reducedMotion`) and `compare.py` says when two sides differ.
- Dark mode: only if the app has it (scan shows `dark:` variants or a theme toggle). Snapshot each screen in both schemes; the receiver names dark files `__dark`.
- Viewports: 1280×800 for everything. Add 390×844 for the two or three most important screens when the app is responsive; mobile spacing drift is common.

## 2. Run the source scan

```bash
python3 <skill>/scripts/scan_source.py <app-root> --md
```

Writes `.design-catalog/scan.json` and prints a summary: stack, routes, components with usage counts, Tailwind classes by category, CSS values, custom properties, inline styles, drift signals. Read the summary; it tells you the styling system, whether shadcn or another library is present, whether tokens already exist (`semantic_tokens_defined`), and which component kinds have several implementations. Its **Component candidates** section lists what the screens write out repeatedly instead of sharing, as observations to put to the owner under working names: CSS component classes (`@layer components`, `@apply`) with their uses and hand-copied look-alikes, buttons, inputs and cards written out by hand in several files, headless primitives (Radix, Headless UI, Base UI, Ark) assembled by hand in several files, and any other element styled the same way three times or more (a heading, a nav link), which it reports without a name. For each one it also says what the hand-written uses share and where they differ, property by property: the material for the component's API. Three things it keeps apart on purpose: icon-only buttons (square, no label) are their own item, not copies of `Button`; an input inside a group component (`FieldGroup`) or one that draws no box of its own is listed under "left alone as intended", not as a bypass of `Field`; and rounded containers are grouped by the paint classes the code writes for them (`bg-panel`, `border border-line`), apart from the ones that are probably not cards (a fixed bar, a frame with no padding, a decoration), each with file and line. It works from source alone, so a dialog that is closed whenever you measure is still found; use it to decide which overlays to open in step 3. In a monorepo, run it on the app package, not the repo root.

Add `.design-catalog/` to `.gitignore` if it is not there (it holds working files only).

## 3. Snapshot every screen

Each snapshot is one JSON file: every visible element with its computed styles (colour, background, border, radius, shadow, font, spacing), bounding box, text, class attribute and nearest React component names. Three ways, in order of preference:

**A. Your browser tool.** Start the receiver in the background, then for each screen: open the URL at the viewport, wait for it to settle, evaluate the collector file in the page. The collector posts the snapshot to the receiver and returns a one-line confirmation, so no large payload comes back through the tool.

```bash
node <skill>/scripts/receive.mjs --out .design-catalog/snapshots   # keep running; Ctrl-C when done
```

Then in the page: evaluate the contents of `<skill>/scripts/collect-styles.js` (tools that take a file path can point at it directly; the file is a single async expression, evaluate it as a script, not as a function). Take a full-page screenshot of each screen as well and keep it next to the snapshot when the tool allows saving there (same file stem, `.png`); the report embeds it.

**B. Playwright or Puppeteer, if the project or your environment already has one.** Nothing is installed by this skill.

```bash
node <skill>/scripts/snapshot.mjs --base http://localhost:3000 --paths / /tasks /tasks/101 /settings /login --screenshot
```

Options: `--viewport 390x844` (repeatable), `--scheme dark --dark-class dark`, `--storage-state auth.json`, `--cookie name=value`, `--paths-file screens.txt`, `--steps screens.json` (below), `--browser <path>` (with `puppeteer-core` it uses the installed Chrome when this is not given), `--driver <dir>` (a folder whose `node_modules` holds the driver, when the app has none; the script otherwise looks in the app, next to itself and in `$HOME`), `--help`. Reduced motion is emulated unless you pass `--keep-motion`. It exits with code 2 and instructions for A when no driver is found.

Either way the collector settles animations before it reads styles: one that ends is finished, one that loops is held at its first frame while measuring and then resumed. That covers CSS animations and transitions. Motion driven by script (a canvas, a timer, a carousel) is only still when the app honours reduced motion.

**C. No browser at all.** Skip snapshots; run `analyze.py` is not possible, so work from `scan.json` alone: palette families, arbitrary values, duplicate component kinds and inline styles are still visible there. Say plainly in the report that colours were not measured and that consolidation is proposed from source only; do not claim visual verification later.

### States

Snapshots capture the resting state. For the states that matter (hover on primary buttons, focus on inputs, open menus, selected tabs), trigger the state with the browser tool, then evaluate the collector with a filter so only that element is captured:

```js
window.__dc = { filter: "main form", label: "tasks-101-input-focus" }
```

followed by the collector. Do this for a handful of elements where behaviour must be preserved (focus ring colour, hover shade); it is evidence for `DESIGN.md`, not input to the clustering.

**Open dialogs** are measured as their own snapshot, because closed ones are not on screen. For each dialog the scan lists (one per distinct size or variant is enough), open it, then collect only the dialog:

```js
window.__dc = { filter: "[role=dialog], [role=alertdialog], dialog[open]", label: "settings-delete-open__1280" }
```

With `snapshot.mjs`, `--open "/settings::button[data-delete]"` clicks the trigger after snapshotting `/settings`, saves the dialog that click opened (not one already on the page, such as a cookie banner) as `settings__1280__open-1`, and presses Escape, also after a failed open. An entry without `::`, or for a path not in `--paths`, is reported and skipped. The analysis groups these into a measured dialog family (`M` decisions, with their widths as sizes); the shared structure that never shows (overlay, close button) comes from the scan.

### Screens behind steps

A dialog, the second step of a form or a signed-in page is reached by doing things first. Write those things down once, in `.design-catalog/screens.json`, and run the same file for every measurement: the baseline, each re-measure during apply, and the next review. Do not script them by hand; a state that is reached differently each time is not the same state.

```bash
node <skill>/scripts/snapshot.mjs --base http://localhost:3000 --steps .design-catalog/screens.json --screenshot
node <skill>/scripts/snapshot.mjs --steps .design-catalog/screens.json --check   # validate and print the plan, no browser
```

```json
{
  "screens": [
    {
      "name": "delete-dialog",
      "steps": [
        { "goto": "/settings" },
        { "click": { "text": "Delete my shape" } },
        { "wait": "[role=dialog]" },
        { "snapshot": { "label": "settings-delete-dialog", "filter": "dialog" } }
      ]
    },
    {
      "name": "editor-step-2-signed-in",
      "viewport": ["1280x800", "390x844"],
      "steps": [
        { "setCookie": { "name": "dev_user", "value": "maya" } },
        { "goto": "/edit" },
        { "type": { "selector": "input[name=name]", "text": "Maya" } },
        { "click": { "text": "Next" } },
        { "wait": "form[data-step='2']" },
        { "snapshot": "edit-step-2" }
      ]
    }
  ]
}
```

The first screen opens a dialog and measures only the dialog. The second signs in through the app's dev cookie, fills a field, moves to the next step and measures the whole page at two viewports.

| Step | Value |
|---|---|
| `goto` | A path on `--base`, or a full URL. |
| `setCookie` | `{ "name", "value" }` or `"name=value"`, on the base URL's host. Put it before the `goto` that needs it. Use the sign-in route the app has for development (a dev cookie, a seeded session); never a real account's password in this file. |
| `click`, `hover` | A CSS selector, or `{ "text": "Delete my shape" }` for the visible button, link or tab with exactly that text (`"contains": true` to match part of it). Prefer text: it survives a migration that changes the markup. When several visible elements have that text the step fails and says how many; add `"nth": 2` (from 1, in page order) or use a selector. It never picks one silently. |
| `type` | `{ "selector", "text" }`. Replaces what the field holds. |
| `press` | A key: `"Escape"`, `"Enter"`, `"Tab"`. |
| `wait` | Milliseconds, or a CSS selector to wait for. Prefer a selector. |
| `snapshot` | A label, or `{ "label", "filter", "fullPage" }`. Saved as `<label>__<width>.json`. `filter` measures part of the page: `"dialog"` for the open dialog, or a CSS selector. `fullPage` is for the screenshot. |

Two things keep a steps snapshot from distorting the analysis:

- **Each screen votes once.** "The most used value" is counted per screen, not per snapshot. When a path is measured more than once (a second viewport, a state reached by steps), the plain measurement at the widest viewport counts in full, and in every other snapshot of that path only what is new or styled differently counts: the opened dialog, the selected chip, a padding that changes on a phone. A heading that is smaller at another viewport width is the same title sized on purpose, so it is not listed as another look. So measuring a screen more carefully does not make its values look more popular. The summary says how many snapshots were repeats and how much of each counted. A `filter` on a state's snapshot is still worth using: it keeps the file small and the comparison focused.
- **Focus is dropped before a snapshot**, so a field that was typed into is measured at rest, not with its focus ring. To measure the focus state on purpose, set `"keepFocus": true` on the snapshot and give it a `filter` for that field.

A screen may set `viewport` (one `"WxH"` or a list); without it the `--viewport` values apply. Each screen runs in a fresh browser context, so a cookie set for one never leaks into the next. A step that fails stops its screen and the run exits 1, naming the step: nothing is measured in a state that was not reached. A click on something covered (a fixed bar over a button at the bottom of the page) is reported as covered instead of landing on the wrong element.

With a browser tool (way A), the same file is the checklist: do each step by hand in the same order, then evaluate the collector with the step's label and filter.

### Measure twice before trusting a comparison

Two measurements of unchanged code must be identical, or every later comparison reports changes nobody made. So the baseline is taken twice:

```bash
# run 1 -> .design-catalog/snapshots (the run that is analysed); copy it: cp -r .design-catalog/snapshots .design-catalog/before
# run 2 -> .design-catalog/snapshots again, same commands and steps file, nothing changed in between
python3 <skill>/scripts/compare.py .design-catalog/before .design-catalog/snapshots --out .design-catalog/compare.md
```

It must pass with zero changes. If it does not, find what moves, in this order:

1. Reduced motion not emulated, or on one run only (`compare.md` says so). Emulate it for both.
2. Content that changes by itself: a clock, a relative date ("2 minutes ago"), a random avatar, a rotating tip, data another process writes. Freeze it with the app's own means (a fixed seed, a dev flag, a fixture account).
3. A slow screen measured before it settled: raise `--wait`, or add a `wait` step for the element that arrives last.
4. Motion driven by script that ignores reduced motion. If it cannot be stilled, record the elements that differ and leave exactly those out of later comparisons:

```bash
python3 <skill>/scripts/compare.py .design-catalog/before .design-catalog/snapshots --write-unstable .design-catalog/unstable.json
# from then on
python3 <skill>/scripts/compare.py .design-catalog/before .design-catalog/snapshots --ignore .design-catalog/unstable.json ...
```

Only elements that move or change style are recorded; ones that appear or disappear between runs never fail a comparison and are listed under "Structure" each time. The report counts what was left out. Check those elements by eye after each step and name them in the final report; an ignore list is a known gap, not a pass.

### What the collector cannot see

Pseudo-elements, `::placeholder` styles, hover and focus unless triggered, content behind interaction (dialogs, menus) unless opened first (the scan still finds them in the source), and production builds lose component names. Elements inside closed `<details>` or `display:none` are skipped by design.

## 4. Analyse

```bash
python3 <skill>/scripts/analyze.py --snapshots .design-catalog/snapshots --allowed <token css files>
```

`--allowed` takes the CSS files that declare the app's tokens (`src/app/globals.css`, `tailwind.config` is not CSS so skip it for v3; use the file with `:root { --... }`). It adds a drift section: every colour, radius, shadow and font size on screen that matches no declared token. Before extraction that list is long; after apply it should be near empty, which is how Review mode works.

Outputs in `.design-catalog/`:

- `report.html`: the page the user reviews. Open it in the browser (file URL) and screenshot the top for the conversation when you can.
- `summary.md`: the same decisions as text, for relaying in chat.
- `proposals.json`: the decisions with `approved: null`. You fill in `approved`, `name` and `note` as the user answers; `compare.py` reads the approved ones. Running the analysis again writes a new one with new IDs; a file that already holds answers or notes is kept beside it under a dated name, and the answers have to be copied back by hand. So add missing screens before you start recording answers.
- `drift.md` / `drift.json` with `--allowed`.

The colour threshold (`--threshold`, default 0.03 in OKLab) merges values a person would not tell apart in a UI. Lower it to 0.02 if the app has a deliberately fine grey scale; raise to 0.04 for a very drifted app. White and black never merge with neighbours; a tint never merges with a grey, however pale both are (a value that is exactly a Tailwind grey, such as `slate-100`, counts as a grey even with a blue cast); two pale tints of different hue never merge.

## 5. Read the report before showing it

Check that the clusters make sense for this app. Typical corrections:

- A colour named `primary-soft` is really a selected-row background, or `warning` is the brand orange: rename in `proposals.json` (`name`) before the user sees the report, so the conversation uses the app's vocabulary.
- A "button family" is a switch, an icon button or something selectable (a filter chip, a tab): the analyser separates those and leaves them out of the button looks, but check. It knows a chip from a pressed or selected state or a tab or option role. Without those it goes by the scan having seen the classes switch between two looks, and only for elements inside a component of that chip's file, because a chip's selected state often reuses the primary button's colours. So a chip with no `aria-pressed` in a production build (no component names) is still counted as a button: move it out by hand.
- The Card item groups rounded containers by the looks the code writes and lists the ones it leaves out. The left-out reasons are guesses from padding, position and nesting. Open the screens and move what is wrong before asking ([deciding.md](deciding.md), *Cards*).
- Counts include every list row; a value used 40 times on one screen may be one component rendered 40 times. The report says which component.
- A screen you forgot shows up as a gap (for example no danger button measured because the delete flow was not opened). Snapshot it and re-run.

Then hand the decisions to the user as described in [deciding.md](deciding.md).
