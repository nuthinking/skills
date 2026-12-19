# Applying the decisions to the app

Apply makes the app follow the catalog. It changes real screens, so it works in small verified steps: one decision, one re-measure, one check. The user chose either **all at once** (every approved decision, no pauses, still verified at each step, stop only on a failure) or **batches** (one group at a time, report, wait for "next"). The mechanics are the same.

## Before the first change

- All decisions being applied are approved in `proposals.json` (group or individual). Anything else waits.
- The working tree is clean, or the user knows what else is uncommitted. Note the current commit so a batch can be reverted with one command.
- The before snapshots exist for every screen (`.design-catalog/snapshots/`). Copy them to `.design-catalog/before/` so re-measuring does not overwrite them: `cp -r .design-catalog/snapshots .design-catalog/before`.
- The project's checks are known: typecheck, lint, tests, build. Run them once now so you know what already fails.

## Order of work

1. **Tokens** (greys, accent, status colours, radii, shadows): declare them per [tokens.md](tokens.md). Declaring changes nothing visible. Typecheck and build.
   An approved contrast decision (`A…`, area `contrast`) changes the value of its colour: declare the token with the decision's `to` instead of its `from`. When `to` is another token already on the scale, retire the failing token and map its usages to that one, like a fold. When `side` is `background`, the token that changes is the background's, and every use of it changes.
2. **Colour replacements**, one approved group at a time: replace retired classes and literals with the token classes, over the files the scan lists. Re-measure, compare, check. These are the safest changes: with correct tokens nothing moves and every colour change is in the approved mapping.
3. **Type, spacing and radius snaps**: off-scale sizes to the scale, off-grid padding to the grid, retired radii to the kept ones. These do move layout boxes by a pixel or two; that is the expected effect of the decision, so compare will report layout changes. Check that the only moved elements are the ones carrying the changed value and that nothing wrapped or overflowed; screenshot the screen and look.
4. **The component library** (approved `U` decisions), one component at a time: build it, then move its usages onto it screen by screen, then retire what it replaces. Details below in *Building the library*. Approved look merges (`B`, `I`, `K`, `P`, `M`) are applied here too: the component is built with the surviving look, so moving a variant-B usage onto it is the approved B→A change.
5. **Catalog page** ([catalog-page.md](catalog-page.md)) once the components are settled, then `DESIGN.md` and the `AGENTS.md` section ([agent-rules.md](agent-rules.md)).

In batches mode, a batch is one group from the summary (`G1`), reported when done; for the library group, one component per batch. In all-at-once mode, run through the whole order without pausing, but keep the per-step checks; stop and report at the first failure you cannot fix in place.

## The check after every step

```bash
# re-measure the affected screens into .design-catalog/snapshots (receiver or snapshot.mjs, same viewports as before)
python3 <skill>/scripts/compare.py .design-catalog/before .design-catalog/snapshots --mapping .design-catalog/proposals.json --out .design-catalog/compare.md
```

`compare.py` pairs every element of every screen across the two snapshots and classifies each difference:

- **approved**: a colour, radius, spacing, size or shadow went from a retired value to the survivor of an approved decision. Expected.
- **unapproved**: any other style change. A wrong replacement, a cascade you did not foresee, a component that lost a class.
- **layout**: a bounding box moved or resized beyond the tolerance. For token and colour steps this must be zero. For spacing, radius and type snaps it lists exactly the elements carrying the changed value; anything else moved is a regression.
- **added / removed**: DOM changed. Normal when a component is replaced; read the list to make sure nothing disappeared.

Exit code 1 means unapproved or layout changes. Read `compare.md`, fix or revert, re-measure, and only then continue. Do not continue past a failing compare because "it is probably fine", and do not report visual verification you did not run.

Also after each step: the project's typecheck and lint; after component steps, the tests and a production build. Hover and focus states are not in the snapshots: after migrating a button or input family, hover and focus one instance in the browser and confirm the ring and hover shade match what `DESIGN.md` says.

## Replacement mechanics

Work from the scan's locations (`tailwind.by_category`, `css.colors`, `inline_styles`), not from a global search-and-replace. For each retired value:

- Tailwind classes: anchored replacements that respect variant prefixes and ignore alpha modifiers you have not mapped (`text-gray-500` is not `text-gray-500/60`). Handle `hover:`, `focus:`, `dark:` prefixed forms explicitly; a `hover:bg-indigo-700` maps to `hover:bg-primary-hover`, not to `hover:bg-primary`.
- `cva()`, `clsx()`, `cn()` and template literals: same strings, same rules.
- Arbitrary values (`bg-[#4f46e5]`, `p-[18px]`, `rounded-[10px]`): replace by the token class or scale class.
- Inline `style={{ color: "#6b7280" }}`: replace by a class, or by `var(--color-text-muted)` when it must stay inline.
- CSS files: replace the literal with `var(--...)`.

Keep each replacement commit-sized and reversible. If the project uses Prettier or a formatter, run it on touched files so the diff is only the change.

## Building the library

Each approved `U` decision in `proposals.json` says what to build and from what: `target` (the file), `sources` (the CSS class and its `@apply` utilities, the repeated class strings with their locations, the headless parts and their class strings per file), `copies` (hand-copied look-alikes), `variants`/`sizes`, `retire` (CSS classes to remove at the end), `measured` (the look decisions for this family) and `build_from` (the most-used measured look). `meta.library` says where the app keeps shared UI and what it already has to build with: `folder`, file naming, `as_child` (Radix Slot available), `variants` (cva or tailwind-variants available), `class_merge` (cn/clsx). Templates per primitive, and the Vue, Svelte and Astro forms: [components.md](components.md).

1. **Place.** The app's shared UI folder: `components/ui/` by default, the shadcn alias when shadcn is present, the folder an existing `Button` lives in otherwise. Follow the app's file naming (`button.tsx` or `Button.tsx`). For `action: adopt`, the component exists: extend it with a missing variant if needed, nothing else.
2. **Build it from today's look.** The class string inside the component is the one the screens use now: the `@apply` utilities of the CSS class, verbatim and in order, or the most-used repeated class string, or the headless part classes the files share. Where the copies differ, the most-used one wins (that is `build_from`); the others are variants only if the owner approved them as variants, otherwise they are the approved look merge. Nothing is restyled.
3. **Use only what the app already depends on.** `asChild` through Radix `Slot` only when Radix is installed; otherwise a link form (an `href` prop rendering the app's `Link`). Variants through `cva` only when it is installed; otherwise a plain object of class strings. Class merging through the app's `cn()` when it exists; otherwise join strings. Never add a dependency for the library.
4. **Typecheck, then add it to the catalog page** before migrating anything, and look at it there: every variant and size should render exactly like the screens.

### Migrating usages

One screen (or one file) at a time, for one component:

1. Replace each usage with the component and the right variant: `<button className="btn mt-5" type="submit" disabled={busy}>` becomes `<Button className="mt-5" type="submit" disabled={busy}>`; `<Link href="/create" className="btn">` becomes `<Button asChild><Link href="/create">…</Link></Button>` (or the link form); `<Dialog.Close className="btn-quiet">` becomes `<DialogClose asChild><Button variant="quiet">…</Button></DialogClose>`. A hand-built dialog becomes `<Dialog>` + `<DialogContent>` + `<DialogTitle>`, keeping its own props (`open`, `onOpenChange`, `onOpenAutoFocus`, `aria-describedby`).
2. **Preserve behaviour**: element types (a link stays a link, a `<button>` stays a button with its `type`; do not add a default `type="button"` that would stop a form submitting), handlers, `disabled`, `aria-*`, `data-*`, refs, form submission, focus (autofocus, focus return on close, `onOpenAutoFocus`), keyboard (Escape closes, Enter submits). Text and element order stay the same.
3. **Placement stays at the call site** (`mt-5`, `shrink-0`, `w-full`), passed through `className`. A call site that overrode a *look* utility (`className="field rounded-full"`) worked only because `@layer components` loses to utilities; once the classes live in the component, both are utilities and the CSS order decides. Merge with the app's `cn()` (tailwind-merge) if it has one; otherwise make the override a variant or prop. compare.py flags it as an unapproved change on exactly that element if you miss one.
4. Re-measure the screens touched and compare. **A migration step must show zero unapproved and zero layout changes.** Where a variant-B usage moved onto look A, the changes are the approved B→A ones listed in its look decision, and nothing else. Open dialogs need their opened snapshot re-taken (`snapshot.mjs --open`, or open and collect with a filter).
5. Typecheck, lint, tests and build; hover, focus and press one migrated instance; for a dialog, open it, Tab through it, close it with Escape and check focus returns to the trigger.

When the scan shows zero uses of a CSS component class (re-run `scan_source.py`; its `uses` count for the class must be 0, outside the catalog page), delete the class from the stylesheet. When no usage of a retired component remains (grep the import and the JSX tag), delete its file. Never delete first. Then re-run the scan once more: the `U` item should be gone from `component_candidates`.

## Two things that bite on the first step

- **Stale CSS.** After editing the theme file, confirm the dev server recompiled it before measuring: fetch the page's stylesheet and look for one new utility (`.text-text-muted`) or token (`--color-text-muted`). Turbopack and some Vite setups keep serving the old CSS after a file written by a script; the symptom in `compare.md` is every replaced element going to `rgb(0, 0, 0)` or losing its background. Restart the dev server with a clean cache (`rm -rf .next`, then start) and re-measure; do not "fix" the tokens.
- **Conflicting classes resolved by cascade order.** `clsx("text-zinc-900", done && "text-zinc-400")` rendered dark before only because `text-zinc-900` happened to come later in the generated CSS; after renaming one of them the order flips and the element changes colour. `compare.py` reports it as an unapproved change on exactly those elements. Fix the source (make the classes mutually exclusive, or use `tailwind-merge` via the app's `cn()`), never by adding `!important`.

## When a check fails

- Unapproved colour change on an element you did not touch: a shared class or a CSS cascade changed. Find the rule, scope the replacement, re-run.
- Layout change on a colour step: a replacement changed a class that carried size as well (`border` vs `border-2`, a `rounded-*` with a different radius). Revert that replacement, map it separately.
- Added/removed elements after a token step: the DOM should not change; a component probably crashed or a conditional flipped. Check the console and the dev server output.
- Typecheck failure after a component migration: a prop the old component had is missing on the shared one. Add it as a proper prop or variant, do not spread unknown props to the DOM.

Revert the step (`git checkout -- <files>` or reset to the noted commit) when a fix is not obvious within a few minutes, report it, and continue with the next group; a skipped step is reported, not hidden.

## Finishing a batch

Report per batch, briefly: what changed (groups applied, files touched, for the library: components created, usages migrated, classes and files retired), the compare result (approved count, zero unapproved, layout changes and why), checks run and their results, and what is next. In all-at-once mode, one report at the end with the same content per group. Update the `Decisions` table in `DESIGN.md` with what was applied, and `.gitignore` with `.design-catalog/` if not yet there. Do not commit; show the user the diff summary and let them commit.
