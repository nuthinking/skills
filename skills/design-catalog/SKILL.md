---
name: design-catalog
description: Extract the design system a vibe-coded app already has and make every screen follow it. Measures the running app (computed colours, type, spacing, radii, shadows), scans the source for where each value is written, groups the drift into about ten plain decisions the owner answers one by one, writes semantic tokens into the app's own styling system (Tailwind, shadcn tokens, CSS variables), suggests shared components and their API from what the code repeats, builds the ones the owner chooses, migrates screens onto them in verified steps, and leaves a /design-catalog page, DESIGN.md and an AGENTS.md section. Use whenever someone wants to extract, build, document or clean up a design system, design tokens or style guide from an existing app; complains that screens, buttons, colours or spacing look inconsistent or drifted; asks for a DESIGN.md, a component catalog or a design-system page; or asks whether the app still follows its design system. Also use when changing shared UI in a repo that has DESIGN.md.
---

# Design catalog

A vibe-coded app has a design language; it just was never written down, so every generation drifted a little: four greys for secondary text, three button shapes, a 10px radius here and 16px there. This skill measures what the app actually renders, asks the owner a handful of decisions about what was intended, and makes the app, its tokens, its components, a catalog page and `DESIGN.md` agree.

```text
running app ──measure──▶ snapshots ──analyse──▶ ~10 decisions ──the owner answers──▶ tokens in the app's CSS
source ──scan──▶ where each value lives, which primitives are rebuilt by hand        ▶ components/ui library, screens migrated onto it, verified
                                                                                    ▶ /design-catalog page + DESIGN.md + AGENTS.md rules
```

**Preserve, do not redesign.** The most-used value wins by default; nothing is made "nicer". The one exception is legibility: text that fails WCAG AA contrast on its background is its own decision, with the closest value that passes. **Measure, do not guess.** Colours are judged from computed styles, not class names. **Ask about intent, decide about accident.** Consistent across screens is intent; varying without reason is accident, and the owner confirms. **Components, not copies, where the owner wants them.** What the screens repeat is suggested as one shared component, even when its copies already look the same; the owner says which to make, and "leave it" is an answer. **Read, do not prescribe.** Which components, what they are called and what props they take are read from the app's code (what repeats, what every use shares, what differs) and settled with the owner; the skill brings no component list, names or API of its own, and the names in its reports are working labels. **The code is the catalog.** The page renders the real components; no Storybook, no copies. **Small verified steps.** Every change is re-measured and compared before the next.

**Scope.** Measurement is generic: any web app in a browser. Tokens adapt to the styling system found (Tailwind v4 or v3, shadcn, CSS variables, CSS-in-JS: [references/tokens.md](references/tokens.md)). The component library is React-first (TypeScript, Radix `Slot` for `asChild` when Radix is installed); a plain HTML/CSS site has no component framework, so its CSS classes stay its components and nothing is asked; in Vue, Svelte or Astro the same library is built in their own component formats (`Button.vue`, `Button.svelte`, `Button.astro`) with the same rules: today's classes moved into the component, only the dependencies the app has, every native prop and handler passed through. Templates for both: [references/components.md](references/components.md).

## Choose a mode

| Situation | Mode |
|---|---|
| No `DESIGN.md` and no catalog page | **Extract** |
| Catalog exists, screens still use retired values or components | **Apply** |
| You are changing shared UI, tokens or components in a repo with `DESIGN.md` | **Update** |
| Someone asks whether the app still follows its design, or you suspect drift | **Review** |

Working files go in `.design-catalog/` at the app root (add it to `.gitignore`). Only `DESIGN.md`, the catalog page, the tokens, the `AGENTS.md` section and the migrated code are meant to be committed. Never commit yourself; show the diff.

## Extract

1. **Learn the app.** Run the scanner and read its summary: framework, styling system and Tailwind version, shadcn, UI and icon libraries, routes, components with usage counts, existing tokens, drift signals, and **component candidates**: primitives rebuilt instead of used (CSS component classes and their hand copies, buttons or fields written out in several files, the same headless dialog assembled by hand in several files), found from source so closed dialogs count. Each comes with what its uses share and where they differ, the material for its API. Rounded containers are grouped by the classes the code paints them with, apart from the ones that are probably not cards; icon-only buttons and inputs inside a group component are kept apart from `Button` and `Field`.

   ```bash
   python3 <skill>/scripts/scan_source.py <app-root> --md
   ```

   In a monorepo run it on the app package. If semantic tokens or a component library already exist, the job is to map strays onto them, not to invent a parallel system.

2. **Measure every screen** of the running dev server at 1280×800 (and 390×844 for the two or three main screens if responsive; both colour schemes if the app has dark mode): one snapshot per screen type, including login, settings, empty and error states you can reach, and each dialog the scan lists, opened (one snapshot of the dialog alone). Start the receiver, open each screen with your browser tool, evaluate `scripts/collect-styles.js` in the page; or use `scripts/snapshot.mjs` when Playwright or Puppeteer is already available. Emulate reduced motion (`snapshot.mjs` does by default). Screens reached by doing something first (an opened dialog, step two of a form, a signed-in page) go in a steps file, `.design-catalog/screens.json`, that is re-run for every later measurement. Take a screenshot of each screen as well. Then measure everything a second time and compare the two runs: they must be identical, or nothing later can be trusted. Details, the steps format, states and the no-browser fallback: [references/measuring.md](references/measuring.md).

3. **Analyse.**

   ```bash
   python3 <skill>/scripts/analyze.py --snapshots .design-catalog/snapshots --allowed <css files declaring tokens> --print
   ```

   It reads `.design-catalog/scan.json` from step 1 when it is there. It clusters perceptually identical colours, names them by role (`text-muted`, `border`, `primary`, `danger-soft`), reuses existing tokens where values match, finds off-scale type sizes, off-grid spacing, one-off radii and shadows, and groups buttons, inputs, cards, badges and opened dialogs by their measured shape. It also checks every text element's contrast against the background actually behind it, after the proposed merges, and turns failures into one "hard to read" decision (`A1`…), noting when a merge is what breaks it. It always ends with one **Shared components** group (`U1`…): one item per thing the screens repeat, from the scan's candidates and from measured families with no component, each with its evidence ("Button: class .btn, 23 uses in 12 files, 1 hand-copied variant"; "Dialog: same structure in 4 files"; "the same <h2> written out 4 times in 2 files"), what its uses share and where they differ, and where a component for it would live. These are suggestions under working names. It writes `summary.md` (grouped decisions `G1`…, with the per-value details below them), `proposals.json` (every decision, `approved: null`) and, with `--allowed`, `drift.md`. Add `--html` for `report.html`, a one-page visual with swatches and the rendered variants side by side; open it when a decision needs eyes.

4. **Read before relaying.** Make your corrections in `proposals.json`; running the analysis again rewrites it (an answered file is kept beside it under a dated name, not merged). Rename clusters to the app's vocabulary in `proposals.json` if the suggested names are off, check that counts are not one list rendered forty times, and snapshot any screen you missed. Check each `U` item is one primitive (a selectable chip is not a button) and that an existing `components/ui` is reused, not duplicated. The Card item lists the looks the code writes and the containers it leaves out, with reasons: check both against the screens and correct them. Components, their names and their props come from this app's code and the owner's words, never from a list you bring. [references/deciding.md](references/deciding.md) is the judgement guide: intent versus accident, reusing what exists, which components the library has.

5. **Put the decisions to the owner, one at a time**, in the plain words of the summary's `## Decisions` list, with your recommendation on each. The components group is one question with an answer per item ("U1 the buttons, U2 the fields, U3 the dialog: share each as one component? I recommend yes"), with the name and props you propose for each, taken from the app's code; say why you recommend it, and take "leave it" as an answer. Card is asked with the looks the app already has, in its own words, and what stays out ("Card in the three looks you already have; these six stay as they are"). Offer the details and the visual page rather than pasting them. Record every answer in `proposals.json` (`approved`, `name`, `note`); when the owner decides a different change from the one proposed, add it as a small decision of its own (`area`, `from`, `to`, `approved`, `note`; [references/apply.md](references/apply.md)). Unanswered means not approved.

6. **Ask how to apply**: all at once (no pauses, still verified at each step, stop on the first failure) or in batches (one group per round, report, wait). Then run **Apply** for the approved groups.

7. **Catalog page** at `/design-catalog`, rendering every token and shared component from the real code, shipped with `noindex` and outside the product shell (no app nav or footer, so it reads as an internal reference): [references/catalog-page.md](references/catalog-page.md). Open it, screenshot it, fix what renders wrong.

8. **`DESIGN.md`** at the app root, under 200 lines: the look in a paragraph, token tables, component table, patterns, rules, decisions log, open items. Format and a full example: [references/design-md.md](references/design-md.md).

9. **Agent rules**: add the `## Design catalog` section from [references/agent-rules.md](references/agent-rules.md) to `AGENTS.md` (and `CLAUDE.md` when it holds the real instructions).

10. **Report** with the completion checklist below.

## Apply

The owner approved decisions; make the app follow them. Full mechanics in [references/apply.md](references/apply.md); the shape:

1. Copy the current snapshots to `.design-catalog/before/`. If the code changed since they were proven repeatable, measure again into `snapshots/` with nothing changed and compare: the two runs must be identical before the first edit, or later checks report noise as regressions ([references/measuring.md](references/measuring.md), *Measure twice*). Note the current commit. Run the project's checks once to know what already fails.
2. **Tokens first**: declare the approved tokens in the app's own system ([references/tokens.md](references/tokens.md)). Nothing visible changes. Typecheck.
3. **Replacements, one group at a time**: retired classes and literals to token classes, over the files the scan lists, with anchored replacements that respect variant prefixes and alpha modifiers. Then type, spacing and radius snaps.
4. **The library**, one approved component at a time ([references/apply.md](references/apply.md), templates in [references/components.md](references/components.md)): build it in the app's shared UI folder (`components/ui/` by default, or extend the one that exists) from the most-used measured look, so no screen changes; add it to the catalog page; move its usages onto it one screen at a time, preserving element types, handlers, form submission, focus and keyboard; retire the CSS class or old component only when the scan shows zero uses.
5. **After every step**: re-measure the affected screens the same way as the baseline (same steps file, viewports and motion setting) and compare.

   ```bash
   python3 <skill>/scripts/compare.py .design-catalog/before .design-catalog/snapshots --mapping .design-catalog/proposals.json --out .design-catalog/compare.md
   ```

   It pairs every element across the two measurements and classifies each difference as approved (in the mapping), unapproved, or a layout change. Token, colour and library migration steps must produce zero unapproved and zero layout changes (a usage moving from a retired look to the survivor shows only that approved change); snaps move exactly the elements that carry the changed value and nothing else. Exit code 1 means fix or revert before continuing. Also run typecheck and lint after each step, tests and a build after component steps, and hover and focus one instance of each migrated interactive component by hand.
6. Report per batch (or once at the end for all-at-once): groups applied, files touched, compare result, checks, what is next. Update the decisions table in `DESIGN.md`.

Never remove a component before its usages are gone, never change behaviour (handlers, element types, keyboard, forms) while changing looks, never widen a step because the previous one went well.

## Update

You are adding or changing shared UI in a repo that already has `DESIGN.md`.

1. Read `DESIGN.md` and open `/design-catalog` before writing UI. Use the library components (`components/ui`) and their variants; never rebuild a button, field or dialog from classes.
2. If you add a token, component or variant: add it to the tokens file, the catalog page and `DESIGN.md` in the same change. If you change one, check it on the catalog page and on one real screen.
3. Keep the rules: semantic tokens only, scale values only, no new palette family, font, icon set or radius.
4. If the change is a redesign the owner asked for (a new primary colour), change the token value, not the usages, and record it in the decisions table.

## Review

Someone asks whether the app still follows its design system, or you suspect drift.

1. Measure the screens again (same list and viewports as the last extraction when known) and run the analysis with `--allowed` pointing at the token files. `drift.md` lists every colour, radius, shadow and font size on screen that matches no declared token, with counts, screens and the nearest token.
2. Read `DESIGN.md`'s component table against the scan: new components not in the table, retired ones that came back, usages of inline markup where a shared component exists, and primitives rebuilt from classes again (the scan's component candidates should be empty after an apply).
3. Report the drift as a list with evidence (screen, element, value, nearest token) and a suggested fix for each, plus hygiene: `AGENTS.md` section present, catalog page still renders, `DESIGN.md` tables still true.
4. Only change things if asked; then follow **Apply** for the fixes.

## Rules of evidence

- Computed styles are the truth for what a colour is; the source is the truth for where it is written. Report both.
- Contrast is judged against the element's own and its ancestors' painted backgrounds. Text over images or gradients, and text placed over something that is not its ancestor, is not checked; the summary says how many. Disabled or faded text is exempt, as WCAG allows.
- Snapshots see the resting state. Hover, focus, open menus and dialogs need to be triggered (a steps file, or by hand with a filter) or checked by eye; say which you did. The scan finds closed dialogs in the source either way.
- A comparison is only evidence if two measurements of unchanged code are identical. Elements left out as unstable are a known gap: name them.
- Counts include every list row. Say "the project card, rendered six times", not "six cards". A screen measured several times (another viewport, a state) votes once for the most used value.
- When the scan and the snapshots disagree (a class in the source never appears on screen), the code path is dead or unreached; note it, do not count it.
- Without a browser, work from the scan alone and say that colours were not measured and nothing was visually verified.
- Leave no traces: stop servers you started, revert lockfiles an install rewrote, keep `.design-catalog/` out of git.

## Completion checklist

End an extract (and any apply round) with a short report that covers:

- Screens measured, and any screen type you could not reach
- The decisions taken (group IDs, outcome) and the ones left open
- Tokens declared: file, how many, and which existing ones were reused
- Components: the library created or extended (file, variants, sizes), usages migrated per component, CSS classes and component files retired at zero uses, and any `U` item left open
- Compare results per step: approved, unapproved (should be zero), layout changes and why they were expected
- Checks run (typecheck, lint, tests, build) and their results
- The catalog page URL on the dev server, and that it was screenshotted and looks right
- `DESIGN.md` written or updated; `AGENTS.md` section added
- Known gaps: states not captured, screens not measured, things left under "Open" in `DESIGN.md`
- The diff summary for the owner to review and commit
