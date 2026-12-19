# Building the component library

Read this when building the components the owner chose in the "Shared components" group (`U1`…). Build only those, under the names and with the props settled with the owner. Each component reproduces today's look exactly, so moving a screen onto it changes nothing on screen; [apply.md](apply.md) has the order of work and the checks.

## The app decides, the skill reads

Which components exist, what they are called, which props they take and how they behave all come from this app's code, not from this file. The scan and the analysis report what the screens repeat and where the uses differ; you and the owner turn that into an API. Read each approved item in `proposals.json` before writing anything:

- `sources` and `copies`: every place the element is written, with its classes.
- `api`: per property (fill, text colour, border, shadow, radius, padding, size, type), what every use writes the same (`constant`) and what differs, with the values and how often each is written (`varies`). It reports; it does not decide.
- `existing`: the component the app already has for this, with its variants. That component's props and names are the API; extend it, never replace it.
- `working_name` and `app_words`: whether the item's name is only the scan's label, and what the code already calls the thing (`.btn`, `PrimaryButton`). An item the scan could not name at all (`Repeated <h2>`) has no suggested file: the owner says what it is.

From there, propose the API and confirm it with the owner in the components question:

- What is constant goes into the component.
- A property with a few values that each repeat is a candidate for a prop. Name the prop and its values with the app's own words: an existing component's prop names, the token names in the classes (`bg-panel`, `shadow-raised`), a CSS class the app already has (`.btn-quiet`), or what the owner calls them. If the code offers no word, ask; do not invent a vocabulary.
- A property that differs in almost every use (padding, width, margin) stays where the element is used, passed through `className`.
- A value written once is a one-off: it keeps its classes at that call site.
- Two values that look like the same thing drifted apart are a look decision for the owner, not a prop.

The sections below are worked examples from one app (Tailwind v4, Radix, classes like `bg-text` and `rounded-control`). They show the shape of a component that reproduces today's look; the names, variants, props and parts in them belong to that app. Do not copy them onto another.

## Principles

- **Only what the app repeats and the owner chose**, each in the app's shared UI folder (`meta.library.folder` in `proposals.json`; `components/ui/` by default), named like the app's other component files.
- **Today's classes, moved, not rewritten.** The class string in the component is the `@apply` list of the CSS class it replaces, in the same order, or the class string the screens repeat. Tokens stay tokens (`bg-text`, `rounded-control`); do not "clean up" values.
- **Small, typed API**: `variant` and `size` for the looks the screens actually use, the element's own props passed through, `className` for placement at the call site. Composition for structure (`DialogContent`, `DialogTitle`), not a boolean per page.
- **Only existing dependencies.** `asChild` needs Radix `Slot` (`meta.library.as_child`); `cva` only if installed (`meta.library.variants`); `cn()` only if the app has one (`meta.library.class_merge`). Otherwise a plain object map and a string join, as below.
- **Behaviour belongs to the call site.** The component forwards every prop and ref; it adds no default `type`, no handlers, no focus logic the screens did not have.

## Button

Variants are the CSS classes (`.btn` → default, `.btn-quiet` → quiet) plus approved hand copies (`danger`). Sizes only if the screens use more than one. The shared part of the classes goes in `base`, the differing part in the variant map.

```tsx
// components/ui/Button.tsx: Radix present (Slot), no cva, no tailwind-merge
import type { ComponentProps } from "react";
import { Slot } from "radix-ui"; // with @radix-ui/react-slot: import { Slot } from "@radix-ui/react-slot", then <Slot>

const base = "inline-flex items-center justify-center rounded-full px-6 py-3 font-medium";
const variants = {
  default: "bg-text text-bg transition-opacity hover:opacity-85 disabled:opacity-35", // was .btn
  quiet: "bg-panel text-text transition-colors hover:bg-line disabled:opacity-35", // was .btn-quiet
  danger: "bg-bad text-bg transition-opacity hover:opacity-85 disabled:opacity-50", // was the copy in ShapeSettings
} as const;

type ButtonProps = ComponentProps<"button"> & { variant?: keyof typeof variants; asChild?: boolean };

export function Button({ variant = "default", asChild = false, className, ...props }: ButtonProps) {
  const Comp = asChild ? Slot.Root : "button";
  return <Comp className={[base, variants[variant], className].filter(Boolean).join(" ")} {...props} />;
}
```

- With `cva` installed, the same maps go into `cva(base, { variants: { variant, size }, defaultVariants })`. With `cn()`, use it instead of the join.
- Links: `<Button asChild><Link href="/create">Make my shape</Link></Button>` keeps the `<a>`. Without Radix, add a link form instead: an `href` prop that renders the app's `Link` with the same classes.
- Radix triggers and closes: `<Dialog.Trigger asChild><Button>…</Button></Dialog.Trigger>`; the Radix part keeps its behaviour, the Button gives the look.
- React 18 and older: wrap in `forwardRef` so refs keep working. React 19 passes `ref` as a prop.

## Input, Textarea, Select, Field

`Input` is the styled control, every native prop passed through. Add `Textarea` and `Select` only if the screens have them (they usually share the input's border, radius and padding). A `Field` (label, control, hint or error) only if the screens repeat that stack; otherwise leave labels where they are.

```tsx
export function Input({ className, ...props }: ComponentProps<"input">) {
  return <input className={["w-full rounded-control border border-line bg-bg px-4 py-3 text-text placeholder:text-faint", className].filter(Boolean).join(" ")} {...props} />;
}
```

A call site that changed a look utility (`field rounded-full`) needs `cn()` with tailwind-merge, or a variant (`shape="pill"`): two utilities for the same property in one class attribute resolve by CSS order, not by position in the string.

## Dialog

Wrap the headless primitive the app already uses (Radix, Headless UI, Base UI, Ark); never switch library. Export the parts the screens use, with the shared structure built into `DialogContent`: portal, overlay (the class string every file shared), window, and the close button the files repeat. The window classes the files share go in the base; widths become a `size` prop from the measured or written widths; a layout only one screen has (full screen on phones) stays a `className` or becomes a variant if two screens share it.

```tsx
// components/ui/Dialog.tsx
import type { ComponentProps } from "react";
import { Dialog as D } from "radix-ui";

export const Dialog = D.Root;
export const DialogTrigger = D.Trigger;
export const DialogClose = D.Close;

const sizes = { sm: "max-w-[460px]", md: "max-w-[560px]", lg: "max-w-[1040px]" } as const;

export function DialogContent({ size = "md", className, children, ...props }: ComponentProps<typeof D.Content> & { size?: keyof typeof sizes }) {
  return (
    <D.Portal>
      <D.Overlay className="jr-overlay fixed inset-0 z-40 bg-black/50 backdrop-blur-sm" />
      <D.Content className={["jr-window fixed left-1/2 top-1/2 z-50 w-[calc(100vw-2rem)] -translate-x-1/2 -translate-y-1/2 rounded-panel bg-bg p-7 shadow-dialog outline-none sm:p-9", sizes[size], className].filter(Boolean).join(" ")} {...props}>
        {children}
        <D.Close aria-label="Close" className="absolute right-5 top-5 grid size-10 place-items-center rounded-full bg-panel text-2xl leading-none hover:bg-line">×</D.Close>
      </D.Content>
    </D.Portal>
  );
}

export function DialogTitle({ className, ...props }: ComponentProps<typeof D.Title>) {
  return <D.Title className={["text-balance text-4xl font-semibold leading-[1.1] tracking-[-0.03em]", className].filter(Boolean).join(" ")} {...props} />;
}
```

- If a screen had no close button, or placed it differently, give `DialogContent` a `closeButton={false}` prop rather than a second component, and keep that screen's markup.
- Everything the screens set on `Content` (`onOpenAutoFocus`, `aria-describedby`, `tabIndex`, `style`) passes through untouched; focus behaviour is part of the dialog's behaviour.
- Animation classes and keyframes stay in the stylesheet; the component just uses them.

## Elements the scan keeps apart

These are reported separately so that they are not folded into a component they do not belong to. None of them prescribes a component.

- **Icon-only buttons** (a square of fixed size holding an icon or one character, no label) share no padding, type or often fill with the labelled button, so they are never counted as copies of `Button`. The scan lists them as their own item with what they share and where they differ. Whether they become a small component, a size of the app's button (the item says when the app's `Button` already has one), or stay as written is the owner's call.
- **Inputs inside a group** (a component such as `FieldGroup` that draws the box round a prefix and a transparent input), and inputs that draw no box of their own, are listed under "left alone as intended". The input is bare on purpose; wrapping it in the app's field component would draw a second box. If the screens build the same group by hand in several files, the group is what repeats.
- **Rounded containers that are probably not cards**: see below.

## Cards and other containers

An app has many rounded containers and only some are cards. The `Card` item in `proposals.json` reports both, read from the code and the screens:

- `looks`: the containers grouped by what paints them, each called by the classes the code writes for it (`bg-panel`, `border border-line`, `bg-bg shadow-raised`), with its measured values, paddings, radii and source lines. These are the app's looks; nothing in the skill names them or says how many there should be.
- `left_out`: the rounded containers that are probably something else (a fixed bar, a frame with no padding round media or an illustration, a piece inside one, a full-width section, a menu, a one-off), each with the reason. They stay as written.
- `api`: what all the kept containers share and which properties differ.

Build what the owner approved from that question, and take the API from the evidence:

- One variant per approved look, holding that look's classes exactly as the screens write them. The prop and its values are named with the app's words (see above); if the app's card already has variants, the looks map onto those.
- Padding and radius go into the component only when every use writes the same; when they differ between uses they stay in each use's `className`. Do not add a prop to cover three paddings.
- A look written once stays a `className` on that one container. A left-out container is not moved onto the component and gets no variant.
- Inner parts (a header, a title) only if the screens repeat that structure (the scan lists part classes like `.card-header` under `parts`).
- A use that is a `<section>` or `<li>` keeps its element.

## Badge and other primitives

- **Badge or Chip**: one shape, a variant per colour pair the screens use, named with the app's own words for them. A selectable chip (pressed state) is its own component, not a Badge.
- **Other headless primitives** the scan found assembled by hand (Slider, Popover, Select, Tabs): the same pattern as Dialog, one wrapper exporting the styled parts.

## Vue, Svelte and Astro

The library is React-first, because the usual vibe-coding stack is. The rules are the same in other frameworks; only the component format changes:

- **Vue / Nuxt**: `Button.vue` with `defineProps<{ variant?: "default" | "quiet" }>()`, the class maps in `<script setup>`, `<component :is="href ? NuxtLink : 'button'" :href>` for the link form, `<slot />` for content; attributes fall through to the root element, so native props and handlers are preserved. Wrap Reka UI / Radix Vue for dialogs if the app uses it.
- **Svelte / SvelteKit**: `Button.svelte` with `let { variant = "default", href, class: cls = "", children, ...rest } = $props()`, rendering `<a {href}>` or `<button>` with `{...rest}` and `{@render children()}`. Wrap Bits UI or Melt for dialogs if present; otherwise the native `<dialog>` the app uses.
- **Astro**: `Button.astro` for static buttons and links (`Astro.props`, `<slot />`); interactive primitives (dialogs) stay in the framework the app's islands use, or the native `<dialog>`.

Use only the headless library the app already has, and the same verification: build, add to the catalog page, migrate one screen, compare.
