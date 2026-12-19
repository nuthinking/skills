# Deciding what the design system is

Measurement gives clusters and counts. Deciding gives a design system: which values are the intended ones, what they are called, and which components the screens are built from. This is the step where "preserve the look" and "fix the drift" have to be told apart, and the user is the one who knows which is which. Your job is to make each decision easy to take and impossible to misunderstand.

## Intent versus accident

A vibe-coded app drifts because every generation picked a plausible value with no memory of the last one. So the rule of thumb is: **what is consistent across screens is intent; what varies between screens without a reason is accident.** Concretely:

- Four greys for secondary text on four screens: accident. Keep the most used.
- Two card paddings, one on dense list cards and one on a profile card: possibly intent. Ask.
- Containers the code writes differently on purpose (a filled one, an outlined one, one with a shadow): several looks of card, not one card that drifted. See *Cards* below.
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
- When the answer is a different change from the one proposed (another target value, a new scale, a colour that becomes translucent), add it as its own small decision so the comparison knows it was approved: `{id, area, from, to, approved, note}`, described in [apply.md](apply.md), *Decisions you add by hand*.
- **A question with no proposal.** Some groups are marked "a question; no change proposed": two pale warning backgrounds, two shadows still in use. The values do the same job but are too far apart to be one colour that drifted, so the analysis does not guess. Ask it as it stands ("you have two pale yellows behind warnings: two steps on purpose, or should it be one?") and give no recommendation unless the screens make the answer obvious. Leave `approved` unset on a question group: there is no proposal to approve. "On purpose" is recorded in the group's `note` and nothing changes. "One" becomes a small decision you add by hand, from the value that goes to the value that stays ([apply.md](apply.md)).
- **One wrong value in a right group.** When a merge is right except for one value (a grey track grouped with border greys), set `"keep": true` on that entry of the decision's `members` (or `variants`, for a look decision) and say why in `note`. The rest still merges, and the comparison treats a change to the kept value as unapproved.
- An unanswered decision is not approved. Ask again or leave it for a later batch; never apply it silently.
- If they want everything, "all yes" is a valid answer; set `approved: true` on every group, keep the explicit rejections.

Keep the count of questions low. Ten is normal; thirty means the grouping failed and you should fold decisions together before asking (for example all off-scale type sizes are one question).

## Naming tokens

Semantic names describe the job, not the colour: `text`, `text-muted`, `border`, `surface`, `background`, `primary`, `primary-hover`, `primary-soft`, `danger`, `danger-soft`, `success`, `warning`, `info`, `focus-ring`. Use the app's existing vocabulary first (`brand` if they already have `--color-brand`), then shadcn's names if shadcn is present (`foreground`, `muted-foreground`, `card`, `destructive`), then the list above. Avoid names that encode the value (`indigo-600`, `grey-light`): they lie as soon as the value changes.

Spacing stays Tailwind's numeric scale; do not invent `space-md`. Radii: `--radius-control` (buttons, inputs, badges) and `--radius-card` (cards, dialogs), plus `full`, cover almost every app; add a third only when the measured scale really has three steps. Shadows: `--shadow-card` and, if present, `--shadow-popover`. Type: keep Tailwind's size classes; document the roles (page title, section title, body, caption) in `DESIGN.md` rather than inventing classes.

## Components: suggested from what the code repeats

The design system this skill leaves behind can include a small library: a shared component for each thing the screens repeat, so they use one piece instead of repeating styles. The skill suggests; the owner decides which to make. It brings no list of components an app ought to have, no names and no API: all three are read from this app's code.

**Why suggest one even when every copy already looks the same.** A consistent look written as a CSS class (`.btn` via `@apply`), a class string pasted into twelve files, or the same headless dialog assembled by hand in four files is consistent today and drifts tomorrow: a class cannot have typed variants, cannot render a link or a dialog trigger as a button, and does not stop the next person copying it (the hand-copied `.btn` with a red background is how it starts). That is the case to make to the owner, not a rule to apply to them. An owner who prefers the CSS class, or wants only two of five items, has answered; record it and move on.

So the analysis ends with one decision group, "Shared components" (`U1`…), after the token groups. Each item is something the scan found repeated, with its evidence from the source, which sees what screens never show (a closed dialog): "class .btn, 23 uses in 12 files, 1 hand-copied variant"; "same dialog structure in 4 files"; "the same <h2> written out 4 times in 2 files". What an app repeats differs per app: buttons and fields are common, but so are section headings, nav links, list rows or a stat tile, and the scan reports any element styled the same way in several files, whatever it is. Nothing is raised "for completeness". The bar is a pattern, not an occurrence: a CSS class counts once it is used at least twice in at least two files, markup once it repeats in two files, an unnamed element once it is written three times. Sub-part classes (`.card-header`, `.btn-group`, `.modal-backdrop`) are structure, never variants. A plain HTML/CSS site with no component framework gets no items: there the CSS class is the component, and the group says so.

**Names are working labels.** An item is called by the app's own component when one exists (`Field`, not "Input"). Otherwise the scan uses a plain word for the kind of element it recognised (`Button`, `Card`) or none at all (`Repeated <h2>`), and marks it `working_name`. `app_words` lists what the code already calls it (`.btn`, `.btn-quiet`, `PrimaryButton`). Propose a name from those and from what the owner says; do not carry the working label into the app unasked.

**The API is read, not chosen.** Each item's `api` says what every use writes the same and which properties differ, with values and counts. Propose props from that ([components.md](components.md)), in the app's words, and put the proposal in the question.

Before relaying, read each item against the code:

- **Reuse the library that exists.** If the app has shadcn or a `components/ui/` folder, the item is "use it everywhere" (`action: adopt`), with missing looks as variants of it, in that component's existing prop names. Never build a parallel `Button` next to an existing one. When the existing component is built on a CSS class (`Button` renders `className="btn"`), the class stays; only the screens that use it directly move onto the component.
- **Do not merge things that do different jobs.** The scan groups by element and utilities; you split by meaning. A selectable chip (`aria-pressed`, an `on ?` class) is not a button; a nav link is not a button; a stat tile is not a card; a removable tag is not a status badge. Drop or rename items that are not one primitive, and say so.
- **Icon-only buttons are their own item.** A square button holding an icon or a `×` is not a copy of the labelled button, so the scan lists it apart (under the working name `IconButton`). Whether it becomes a component, a size of the app's button (the item says when the app's `Button` already has one), or stays as written is the owner's call. Do not report it as buttons bypassing `Button`.
- **The API comes from the code.** Each item carries `api`: what every use writes the same, and which properties differ, with values and counts. Propose props from that, named with the app's own words (existing prop names, token names, CSS class names, the owner's terms), and put the proposal in the question. Do not bring a component list, prop names or behaviours from outside the app ([components.md](components.md)).
- **Bare inputs inside a group are intended.** An input inside `FieldGroup` (a box with a prefix and a transparent input), or one with no fill, border or radius of its own, is listed under "left alone as intended". It is not a field that bypasses `Field`; do not raise it.
- **Hand copies are variants only if the owner says so.** The red copy of `.btn` is probably `variant="danger"`; ask in the same answer.
- **One-offs stay one-offs.** The login card being wider is a `className` on `Card`, not a `variant="login"`.

Ask it as one question with an answer per item, each with the name and props you propose and where they come from: "U1 the buttons: one `Button` with the two looks you already have as `.btn` and `.btn-quiet`; U2 the fields; U3 the dialog you build by hand in four files. Share each as one component? I recommend yes to all three." An answer per item is recorded on each `U` decision, with the name and props the owner settled on in `note`; a plain "yes" approves the group; "leave it" is `approved: false` and is not asked again.

### Cards

Card is the primitive with no single look. An app has perhaps twenty rounded containers. Some are cards, in a few looks the code writes on purpose. The rest are not cards: pieces of an illustration, the stage a character stands on, a fixed bottom bar, a frame round an embed or an image, a section that spans the page. Reporting "5 different looks" and proposing one survivor would be redesign, and it would drag the non-cards along.

So the `Card` item arrives sorted, from the measured screens with the scan filling in what was not measured:

- `looks`: the containers grouped by what paints them (fill, border, shadow), each called by the classes the code writes for it, such as `bg-panel` or `border border-line`, with its measured values, paddings, radii and source lines. The skill does not name these looks or decide how many there are; the code does. Padding and radius are listed beside a look, not as part of it: when they differ between uses they stay where each card is used.
- `left_out`: every other rounded container, with the reason: `bar` (fixed or sticky), `frame` (no padding, or it centres one thing: media, an illustration, a list, a table), `nested` (inside a frame or decoration: a piece of an illustration), `decorative` (`aria-hidden`), `overlay` (absolutely positioned: a menu or popover), `section` (spans the page on a wide viewport), `row` (control-sized), `one-off` (a look written for one container only).
- `question`: both as one sentence the owner can answer.

The grouping is read from the code; the reasons for leaving a container out are guesses from padding, position, nesting and size. Before asking, open the screens (or `report.html`) and check every line against what you see:

- A left-out container that is a real card (a card whose only child is a list, a notice the owner calls a card): move it to the look it is written with. A kept container that is decoration (a mock-up of the product inside a landing-page illustration): move it to `left_out` with the reason.
- Name the left-out ones by what they are in this app ("the embed preview", "the save bar", "the six illustration tiles on the homepage"), not by the reason codes.
- Call each look what the app calls it. If its tokens already say it (`bg-panel` is "panel", `shadow-raised` is "raised"), use those words; if the classes are raw values (`bg-white shadow-md`), show the classes and ask the owner for the word.
- If two looks seem to be one card that drifted (the same white card, with a border on three screens and a shadow on two), say so and recommend one; that is a merge the owner approves, recorded as hand-added decisions. Do not assume it.
- Edit `looks`, `left_out` and `question` in `proposals.json` to match, so the apply builds what was asked.

Then put it as one ready-to-answer question, inside the components question, in the app's words: "U3 Card in the three looks you already have, panel, outline and raised, padding set where each is used; these six stay as they are: the save bar, the embed preview, the character stage and the three homepage illustration tiles. Yes?" The owner can answer in one line ("yes, but the embed preview is an outline card") and you record exactly that.

Merge looks when the elements mean the same thing and behave the same: every "primary action" button is one component with one variant; every priority badge is one component with colour variants. Prefer composition over props when a component would otherwise grow a boolean for every page: `Card` with `CardHeader`/`CardContent` children, `Dialog` with `DialogContent`/`DialogTitle`, not `Card` with `title`, `subtitle`, `action`, `footer`, `compact`, `bordered` props. Keep APIs the app already has (shadcn's shapes) rather than inventing new ones.

## What stays out of scope

Icons, illustrations, copy tone, animation choreography and layout grids are part of a design language, but this skill measures and consolidates what computed styles can show: colour, type, spacing, radius, shadow and the component shapes built from them. Mention anything else you noticed (two icon sets, inconsistent empty states) under "Open" in `DESIGN.md` and move on.
