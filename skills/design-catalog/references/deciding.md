# Deciding what the design system is

Measurement gives clusters and counts. Deciding gives a design system: which values are the intended ones, what they are called, and which components the screens are built from. This is the step where "preserve the look" and "fix the drift" have to be told apart, and the user is the one who knows which is which. Your job is to make each decision easy to take and impossible to misunderstand.

## Intent versus accident

A vibe-coded app drifts because every generation picked a plausible value with no memory of the last one. So the rule of thumb is: **what is consistent across screens is intent; what varies between screens without a reason is accident.** Concretely:

- Four greys for secondary text on four screens: accident. Keep the most used.
- Two card paddings, one on dense list cards and one on a profile card: possibly intent. Ask.
- A red for delete buttons and a slightly different red for error badges: accident, unless they are visibly different on purpose. The visual page shows them side by side.
- An indigo for buttons and a lighter indigo for links: could be a real two-step scale. Ask, and offer "one primary plus a hover shade" as the default.
- One screen with a different page width or a different heading size: accident if it is the odd one out, intent if it is a different kind of screen (login, landing page). Say which it looks like.

Prefer the value that is most used, then the one defined in an existing token or shared component, then the one on a standard scale. Never prefer a value because it is "nicer"; that is redesign. Legibility is not taste, though; see below.

## Legibility

"The one you meant" can still be unreadable: a light grey chosen by one generation becomes the official `text-subtle` and spreads to every screen, or merging four greys picks the most used one, which happens to be the lightest. So the analysis checks every text element against WCAG AA (4.5:1, or 3:1 for text 24px and up, or 18.66px and up when bold) on the colour actually behind it, after the proposed merges and folds, and puts the failures in one group, "Text that is hard to read".

- The colour groups keep their preserve-first recommendation. Contrast is a separate decision, so the owner sees both: what was intended, and that it does not read. When a merge is what breaks it, the colour group says so and points to the contrast group.
- Each fix is the closest value that passes: a colour already on the scale when it is about as close, otherwise the nearest Tailwind shade of the same family, otherwise the smallest lightness change. A bigger step that is already on the scale is offered as the alternative. When the text cannot move far enough (white on a pale button), the fix changes the background instead, and says that this changes every use of it.
- Recommend yes. If the owner keeps a failing colour on purpose (decorative IDs, a brand colour they will not touch), record `approved: false` with their reason in `note`, and list it under "Open" in `DESIGN.md`.
- Answers can name a different fix ("A1 use text-muted"): set the decision's `to` to that colour's value and `to_name` to its name.
- What the check cannot see: text over images or gradients, text positioned over something that is not its ancestor, `::placeholder`, hover and focus states. Do not claim the app is accessible because this group is empty; say contrast of the measured resting state passes.

## Reusing what exists

If the app already has semantic tokens (shadcn's `--background`, `--primary`, `--muted-foreground`; a `@theme` block; a `tailwind.config` `extend.colors`), the system already exists and the drift is code that bypasses it. Then the decisions are "map these strays onto these existing tokens", not "invent tokens". `analyze.py` marks clusters that match an existing token. Keep the existing names even when they are not what you would have chosen; renaming a token system is churn the user did not ask for.

Likewise for components: if `components/ui/button.tsx` exists with `cva` variants, that is the button. The inline `<button className="bg-indigo-500 ...">` elsewhere migrates to it, and missing looks become variants of it. See *Components* below for when to create one.

## Relaying decisions

The user reviews decisions one at a time, in plain words, in the conversation. `summary.md` is written for that; `report.html` (with `--html`) adds swatches and rendered variants when words are not enough.

- Lead with the grouped decisions (`G1`…), one line each, exactly as in the summary. Do not paste the details section; offer it ("say G1 details for the six individual merges").
- Translate measurements into things a person sees: "four slightly different greys for secondary text", "buttons come in a small square one and a tall rounded one", not "ΔE 0.018" or selector paths. Contrast ratios are the exception: "2.5:1, needs 4.5:1" is the plain way to say it, with what the text is ("the task IDs on /tasks").
- Give your recommendation on each, in one clause, and say when you are unsure ("the 16px radius on project cards might be deliberate; they are the only big cards").
- When the user answers, record it: in `proposals.json` set `approved` to `true` or `false` on the group, and on individual decisions when they answer at that level. Fix the suggested `name` when they give you the app's own word ("call it `ink`, not `text`"). Put anything they said that constrains the apply in `note`.
- An unanswered decision is not approved. Ask again or leave it for a later batch; never apply it silently.
- If they want everything, "all yes" is a valid answer; set `approved: true` on every group, keep the explicit rejections.

Keep the count of questions low. Ten is normal; thirty means the grouping failed and you should fold decisions together before asking (for example all off-scale type sizes are one question).

## Naming tokens

Semantic names describe the job, not the colour: `text`, `text-muted`, `border`, `surface`, `background`, `primary`, `primary-hover`, `primary-soft`, `danger`, `danger-soft`, `success`, `warning`, `info`, `focus-ring`. Use the app's existing vocabulary first (`brand` if they already have `--color-brand`), then shadcn's names if shadcn is present (`foreground`, `muted-foreground`, `card`, `destructive`), then the list above. Avoid names that encode the value (`indigo-600`, `grey-light`): they lie as soon as the value changes.

Spacing stays Tailwind's numeric scale; do not invent `space-md`. Radii: `--radius-control` (buttons, inputs, badges) and `--radius-card` (cards, dialogs), plus `full`, cover almost every app; add a third only when the measured scale really has three steps. Shadows: `--shadow-card` and, if present, `--shadow-popover`. Type: keep Tailwind's size classes; document the roles (page title, section title, body, caption) in `DESIGN.md` rather than inventing classes.

## Components: one per primitive the app uses

The design system this skill leaves behind includes a small library: one canonical component for each primitive the app actually uses, so screens use `<Button>`, `<Input>`, `<Dialog>` instead of repeating styles. **This is the default even when every copy already looks the same.** A consistent look written as a CSS class (`.btn` via `@apply`), a class string pasted into twelve files, or the same Radix dialog assembled by hand in four files is consistent today and drifts tomorrow: a class cannot have typed variants, cannot render a link or a dialog trigger as a button, and does not stop the next person copying it (the hand-copied `.btn` with a red background is how it starts). Measured looks decide *which look* a component has; they do not decide *whether* it exists.

So the analysis always ends with one decision group, "Shared components" (`U1`…), after the token groups. Each item names a primitive and its evidence from the source scan, which sees what screens never show (a closed dialog): "Button: class .btn, 23 uses in 12 files, 1 hand-copied variant"; "Dialog: same structure in 4 files". Typical set: Button (variants, sizes, a link or `asChild` form), Input/Field (plus Textarea and Select if used), Dialog (sizes, title, close), Card, Badge or Chip. Only what the app uses; nothing aspirational, no component "for completeness". The bar for raising an item is a pattern, not an occurrence: a CSS class counts once it is used at least twice in at least two files, markup once it repeats in two files. Sub-part classes (`.card-header`, `.btn-group`, `.modal-backdrop`) are structure for the component (`CardHeader`), never variants. A plain HTML/CSS site with no component framework gets no items: there the CSS class is the component, and the group says so.

Before relaying, read each item against the code:

- **Reuse the library that exists.** If the app has shadcn or a `components/ui/` folder, the item is "use it everywhere" (`action: adopt`), with missing looks as variants of it. Never build a parallel `Button` next to an existing one. When the existing component is built on a CSS class (`Button` renders `className="btn"`), the class stays; only the screens that use it directly move onto the component.
- **Do not merge things that do different jobs.** The scan groups by element and utilities; you split by meaning. A selectable chip (`aria-pressed`, an `on ?` class) is not a button; a nav link is not a button; a stat tile is not a card; a removable tag is not a status badge. Drop or rename items that are not one primitive, and say so.
- **Hand copies are variants only if the owner says so.** The red copy of `.btn` is probably `variant="danger"`; ask in the same answer.
- **One-offs stay one-offs.** The login card being wider is a `className` on `Card`, not a `variant="login"`.

Ask it as one question with per-component answers: "U1 Button, U2 Input, U3 Dialog: make these components? Recommend yes to all." An answer per component is recorded on each `U` decision; a plain "yes" approves the group.

Merge looks when the elements mean the same thing and behave the same: every "primary action" button is one component with one variant; every priority badge is one component with colour variants. Prefer composition over props when a component would otherwise grow a boolean for every page: `Card` with `CardHeader`/`CardContent` children, `Dialog` with `DialogContent`/`DialogTitle`, not `Card` with `title`, `subtitle`, `action`, `footer`, `compact`, `bordered` props. Keep APIs the app already has (shadcn's shapes) rather than inventing new ones.

## What stays out of scope

Icons, illustrations, copy tone, animation choreography and layout grids are part of a design language, but this skill measures and consolidates what computed styles can show: colour, type, spacing, radius, shadow and the component shapes built from them. Mention anything else you noticed (two icon sets, inconsistent empty states) under "Open" in `DESIGN.md` and move on.
