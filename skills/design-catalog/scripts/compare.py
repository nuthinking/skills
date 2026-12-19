#!/usr/bin/env python3
"""design-catalog: compare before/after snapshots of the same screens and report what changed.

Usage:
    python3 compare.py <before-dir> <after-dir> [--mapping .design-catalog/proposals.json]
                       [--all-approved] [--tolerance 1] [--out compare.md] [--json compare.json]
                       [--write-unstable unstable.json] [--ignore unstable.json]

Pairs files by name (home__1280.json in both folders). For every element it matches across the two
snapshots it checks:
  - layout: the bounding box must be the same (within --tolerance px); a move or resize is a regression
  - text: must be the same
  - style: every changed property must be an approved change: colour A -> colour B where an approved
    decision in the mapping has A among its members and B as the survivor (or an approved existing token);
    spacing/radius/font-size/shadow from -> to likewise; an approved contrast fix (area "contrast") moves its
    colour, and everything merged into it, to the fixed value. Anything else is an unapproved change.
Elements present on one side only are listed as added/removed.

Exit code 0 when there are no layout regressions and no unapproved style changes, 1 otherwise.
Use --all-approved to treat every decision in the mapping as approved (when the user chose "all at once").

One value inside an approved decision can be held back: set "keep": true on that entry of its `members`
(colours, headings) or `variants` (button, input, card, badge looks). The rest still merges.

Decisions added to the mapping by hand need only {id, area, from, to, approved, note}; area is color,
font_size, font_weight, radius, spacing or shadow, and `from` may be a list. A decision that cannot be
read is skipped with a warning (stderr and the report) and approves nothing.

Repeatability: compare two measurements of unchanged code with no mapping. It must pass. If it does not,
--write-unstable FILE records the elements that differ anyway, and --ignore FILE leaves them out of
later compares (they are counted in the report, to be checked by eye).
Standard library only.
"""

from __future__ import annotations

import argparse
import glob
import json
import os
import re
import sys
from collections import defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dc_colors as C  # noqa: E402

COLOR_PROPS = {"color", "background-color", "border-color", "border-top-color", "border-right-color", "border-bottom-color", "border-left-color", "outline-color"}
LENGTH_PROPS = {"padding-top", "padding-right", "padding-bottom", "padding-left", "margin-top", "margin-right", "margin-bottom", "margin-left", "row-gap", "column-gap", "border-radius", "font-size", "border-width", "line-height", "letter-spacing", "min-height", "max-width"}
IGNORE_PROPS = {"transition-property", "transition-duration", "transition-timing-function", "cursor"}


def px(v):
    m = re.match(r"^(-?\d*\.?\d+(?:e[-+]?\d+)?)px$", str(v).strip()) if v is not None else None
    return float(m.group(1)) if m else None


def load(folder: str) -> dict[str, dict]:
    out = {}
    for f in sorted(glob.glob(os.path.join(folder, "*.json"))):
        try:
            with open(f, encoding="utf-8") as fh:
                d = json.load(fh)
        except (OSError, ValueError):
            continue
        if isinstance(d, dict) and d.get("version") == 1 and "elements" in d:
            out[os.path.basename(f)] = d
    return out


AREA_ALIASES = {"colour": "color", "font-size": "font_size", "fontsize": "font_size", "border-radius": "radius", "box-shadow": "shadow", "font-weight": "font_weight"}
# areas whose approved decisions change values on screen, so compare.py needs their before -> after
VALUE_AREAS = ("color", "contrast", "font_size", "radius", "spacing", "shadow", "font_weight")
LENGTH_KINDS = {"spacing": "spacing", "radius": "radius", "font_size": "font-size", "font_weight": "font-weight"}


def num(v) -> float | None:
    """A length as px: 14, "14", "14px", "0.875rem"."""
    if isinstance(v, bool) or v is None:
        return None
    if isinstance(v, (int, float)):
        return float(v)
    m = re.match(r"^(-?\d*\.?\d+)(px|rem)?$", str(v).strip())
    return (float(m.group(1)) * (16 if m.group(2) == "rem" else 1)) if m else None


def as_list(v) -> list:
    return [] if v is None else list(v) if isinstance(v, (list, tuple)) else [v]


def same_color(a: C.Color, b: C.Color, tol: float = 0.006) -> bool:
    """The same colour and the same alpha: #111112 is not #1111129e."""
    return C.delta(a, b) < tol and abs(a[3] - b[3]) < 0.02


class Mapping:
    """Approved before -> after values, by kind. A decision it cannot read is skipped with a warning, never a
    crash: what it would have approved then shows up as unapproved, which is the safe way to be wrong."""

    def __init__(self, proposals: dict | None, all_approved: bool):
        self.colors: list[tuple[C.Color, C.Color, str]] = []  # (from, to, decision id)
        self.lengths: dict[str, list[tuple[float, float, str]]] = defaultdict(list)
        self.shadows: list[tuple[str, str, str]] = []
        self.allowed_colors: list[tuple[C.Color, str]] = []  # survivors / tokens: any change *to* one of these from an approved member
        self.approved_ids: list[str] = []
        self.warnings: list[str] = []
        if not isinstance(proposals, dict):
            return
        decisions = []
        for n, d in enumerate(proposals.get("decisions") or [], 1):
            if not isinstance(d, dict):
                self.warnings.append(f"decision {n} is not an object; skipped")
                continue
            if not d.get("id"):
                d = dict(d, id=f"decision-{n}")
                self.warnings.append(f"{d['id']} has no id; give it one so reports can name it")
            decisions.append(d)
        # a decision inherits its group's answer unless it has its own
        group_of: dict[str, dict] = {}
        for g in proposals.get("groups") or []:
            for did in (g.get("decisions") or []) if isinstance(g, dict) else []:
                group_of[did] = g
        by_id = {d["id"]: d for d in decisions}

        def approved(d: dict) -> bool:
            if d.get("approved") is True:
                return True
            if d.get("approved") is False:
                return False
            g = group_of.get(d["id"])
            if g and g.get("approved") is True:
                return True
            if g and g.get("approved") is False:
                return False
            return all_approved

        def area_of(d: dict) -> str:
            a = str(d.get("area") or "").strip().lower()
            return AREA_ALIASES.get(a, a)

        # an approved contrast fix replaces a cluster's final value, after any merge or fold into it
        redirect = {}
        for d in decisions:
            if area_of(d) == "contrast" and d.get("cluster") and approved(d):
                to = C.parse(str(d.get("to") or ""))
                if to:
                    redirect[d["cluster"]] = to
        for d in decisions:
            if not approved(d):
                continue
            self.approved_ids.append(d["id"])
            try:
                why = self._read(d, area_of(d), by_id, approved, redirect)
            except (KeyError, TypeError, ValueError, AttributeError, IndexError) as e:
                why = f"could not be read ({type(e).__name__}: {e})"
            if why:
                self.warnings.append(f"{d['id']} skipped: {why}")

    def _colors_from(self, d: dict, to: C.Color) -> int:
        """Every colour a decision retires, from its members and from a hand-written `from`."""
        n = 0
        # a member marked "keep": true stays as it is: the rest of the group still merges
        values = [m.get("value") or m.get("hex") if isinstance(m, dict) else m for m in d.get("members") or [] if not (isinstance(m, dict) and m.get("keep"))] + as_list(d.get("from"))
        for v in values:
            frm = C.parse(str(v)) if v is not None else None
            if frm:
                self.colors.append((frm, to, d["id"]))
                n += 1
        return n

    def _read(self, d: dict, area: str, by_id: dict, approved, redirect: dict) -> str | None:
        """Add what decision d approves. Returns why it was skipped, or None."""
        did = d["id"]
        if area == "contrast":
            to = C.parse(str(d.get("to") or ""))
            if not to:
                if "fails" in d or "worst_ratio" in d:
                    return "the analysis found no single fix for this contrast failure, so approving it approves no change; set `to` to the colour the owner chose"
                return "a contrast decision needs `to` (the colour that passes)"
            self.allowed_colors.append((to, did))
            if not self._colors_from(d, to):
                return "a contrast decision needs `from` (the colour it replaces) or `members`"
        elif area == "color":
            to = C.parse(str(d.get("survivor") or ""))
            if to:
                # a fold redirects the whole cluster to another cluster's survivor
                target, hops = d, 0
                while target.get("fold_into") and target["fold_into"] in by_id and approved(by_id[target["fold_into"]]) and hops < 5:
                    target = by_id[target["fold_into"]]
                    hops += 1
                to = C.parse(str(target.get("survivor") or "")) or to
                to = redirect.get(target["id"]) or to
            # a hand-added decision says it directly: from -> to
            to = C.parse(str(d.get("to") or "")) if d.get("to") is not None else to
            if not to:
                return "a colour decision needs `from` and `to` (CSS colours), or `survivor` and `members`"
            self.allowed_colors.append((to, did))
            if not self._colors_from(d, to):
                return "a colour decision needs `from` (the colour or colours it replaces) or `members`"
        elif area in LENGTH_KINDS:
            froms, to = [num(v) for v in as_list(d.get("from"))], num(d.get("to"))
            if to is None or not froms or None in froms:
                return f"a {area} decision needs `from` and `to` as px numbers (13, \"13px\"); `from` may be a list"
            for f in froms:
                self.lengths[LENGTH_KINDS[area]].append((f, to, did))
        elif area == "shadow":
            froms, to = as_list(d.get("from_normalized") or d.get("from")), d.get("to_normalized") or d.get("to")
            if not froms or not to or not all(isinstance(v, str) for v in froms + [to]):
                return "a shadow decision needs `from` and `to` as box-shadow values (\"none\" for no shadow); `from` may be a list"
            for f in froms:
                self.shadows.append((f, to, did))
        elif area == "heading":
            s = d.get("survivor") or {}
            for m in d.get("members") or []:
                if m.get("keep"):
                    continue
                if m.get("size") and s.get("size"):
                    self.lengths["font-size"].append((float(m["size"]), float(s["size"]), did))
                c_from, c_to = C.parse(m.get("color") or ""), C.parse(s.get("color") or "")
                if c_from and c_to:
                    self.colors.append((c_from, c_to, did))
        elif area in ("button", "input", "card", "badge", "dialog"):
            surv = (d.get("survivor") or {}).get("signature", {})
            for v in (d.get("variants") or [])[1:]:
                if v.get("keep"):
                    continue  # this look stays as it is
                sig = v.get("signature", {})
                for k in set(sig) | set(surv):
                    a, b = sig.get(k), surv.get(k)
                    if a is None or b is None or a == b:
                        continue
                    if k in COLOR_PROPS:
                        ca, cb = C.parse(a), C.parse(b)
                        if ca and cb:
                            self.colors.append((ca, cb, did))
                    elif k == "box-shadow":
                        self.shadows.append((a, b, did))
                    else:
                        pa, pb = px(a), px(b)
                        if pa is not None and pb is not None:
                            kind = "radius" if k == "border-radius" else "font-size" if k == "font-size" else "spacing"
                            self.lengths[kind].append((pa, pb, did))
                        elif k == "font-weight":
                            self.lengths["font-weight"].append((float(a), float(b), did))
        elif d.get("from") is not None and d.get("to") is not None:
            # it names a change but not one of the areas checked here: say so rather than pass silently
            return f"area \"{d.get('area')}\" is not one compare.py checks; use color, font_size, font_weight, radius, spacing or shadow"
        return None

    def color_ok(self, a: str, b: str) -> str | None:
        ca, cb = C.parse(a), C.parse(b)
        if not ca or not cb:
            return None
        if same_color(ca, cb, 0.004):
            return "same"
        for frm, to, did in self.colors:
            if same_color(ca, frm) and same_color(cb, to):
                return did
        return None

    def length_ok(self, kind: str, a: str, b: str) -> str | None:
        pa, pb = px(a), px(b)
        if pa is None or pb is None:
            return None
        if abs(pa - pb) < 0.01:
            return "same"
        for frm, to, did in self.lengths.get(kind, []):
            if abs(pa - frm) < 0.51 and abs(pb - to) < 0.51:
                return did
        return None

    def shadow_ok(self, a: str, b: str) -> str | None:
        na, nb = norm_shadow(a), norm_shadow(b)
        if na == nb:
            return "same"
        for frm, to, did in self.shadows:
            if norm_shadow(frm) == na and norm_shadow(to) == nb:
                return did
        return None


def norm_shadow(s: str) -> str:
    """One spelling per shadow, so a hand-written `0 12px 30px rgb(0 0 0 / 0.1)` equals the computed
    `rgba(0, 0, 0, 0.1) 0px 12px 30px 0px`: per layer the colour as hex, then x y blur spread in px, then
    `inset`. The empty transparent layers Tailwind emits for its ring slots are dropped."""
    s = (s or "").strip()
    if not s or s == "none":
        return "none"
    out = []
    for layer in (l.strip() for l in re.split(r",(?![^(]*\))", s)):
        if not layer:
            continue
        color, nums, inset, odd = None, [], False, False
        for t in re.findall(r"[a-zA-Z-]+\([^)]*\)|\S+", layer):
            n = re.fullmatch(r"(-?\d*\.?\d+)(px)?", t)
            if t == "inset":
                inset = True
            elif n and (n.group(2) or float(n.group(1)) == 0):
                nums.append(float(n.group(1)))
            elif C.parse(t):
                color = C.parse(t)
            else:
                odd = True
        if odd or not 2 <= len(nums) <= 4:
            out.append(re.sub(r"\s+", " ", layer))  # not a shadow this reads (var(), em): compared as written
            continue
        if color and color[3] < 0.004 and not any(nums):
            continue
        nums += [0.0] * (4 - len(nums))
        out.append(" ".join([C.to_hex(color) if color else "currentcolor"] + [f"{n:g}px" for n in nums] + (["inset"] if inset else [])))
    return ", ".join(out) if out else "none"


def match_elements(before: dict, after: dict, tolerance: float) -> tuple[list[tuple[dict, dict]], list[dict], list[dict]]:
    """Pair elements across snapshots: by selector path first, then by tag+text+position."""
    a_by_sel = {e["sel"]: e for e in after["elements"]}
    used = set()
    pairs = []
    rest = []
    for e in before["elements"]:
        m = a_by_sel.get(e["sel"])
        if m and m["t"] == e["t"] and id(m) not in used:
            pairs.append((e, m))
            used.add(id(m))
        else:
            rest.append(e)
    remaining_after = [e for e in after["elements"] if id(e) not in used]
    still = []
    for e in rest:
        cand = None
        for m in remaining_after:
            if id(m) in used or m["t"] != e["t"]:
                continue
            if (e.get("txt") or "") != (m.get("txt") or ""):
                continue
            if all(abs(x - y) <= max(tolerance, 2) for x, y in zip(e["r"], m["r"])):
                cand = m
                break
        if cand:
            pairs.append((e, cand))
            used.add(id(cand))
        else:
            still.append(e)
    added = [e for e in after["elements"] if id(e) not in used]
    return pairs, still, added


def compare_screen(name: str, before: dict, after: dict, mapping: Mapping, tolerance: float, ignore: set | frozenset = frozenset()) -> dict:
    """ignore: selectors of elements known to differ between two runs of unchanged code (see --ignore)."""
    pairs, removed, added = match_elements(before, after, tolerance)
    layout, text, approved, unapproved, ignored = [], [], [], [], []
    notes = []
    if before.get("viewport") and after.get("viewport") and before["viewport"] != after["viewport"]:
        notes.append(f"measured at different viewports ({before['viewport'].get('width')}x{before['viewport'].get('height')} before, {after['viewport'].get('width')}x{after['viewport'].get('height')} after)")
    if before.get("reducedMotion") is not None and after.get("reducedMotion") is not None and before["reducedMotion"] != after["reducedMotion"]:
        notes.append("measured with different motion settings (reduced motion on one side only); animated elements will differ")
    for b, a in pairs:
        if b["sel"] in ignore:
            ignored.append(b["sel"])
            continue
        if any(abs(x - y) > tolerance for x, y in zip(b["r"], a["r"])):
            layout.append({"sel": b["sel"], "tag": b["t"], "text": b.get("txt", ""), "component": " < ".join(b.get("rc", [])[:2]), "before": b["r"], "after": a["r"]})
        if (b.get("txt") or "") != (a.get("txt") or ""):
            text.append({"sel": b["sel"], "before": b.get("txt", ""), "after": a.get("txt", "")})
        sb = before["styles"][b["s"]] if 0 <= b["s"] < len(before["styles"]) else {}
        sa = after["styles"][a["s"]] if 0 <= a["s"] < len(after["styles"]) else {}
        for prop in sorted(set(sb) | set(sa)):
            if prop in IGNORE_PROPS:
                continue
            vb, va = sb.get(prop), sa.get(prop)
            if vb == va:
                continue
            verdict = None
            if prop in COLOR_PROPS:
                verdict = mapping.color_ok(vb or "rgba(0, 0, 0, 0)", va or "rgba(0, 0, 0, 0)")
            elif prop == "box-shadow":
                verdict = mapping.shadow_ok(vb or "none", va or "none")
            elif prop in LENGTH_PROPS:
                kind = "radius" if prop == "border-radius" else "font-size" if prop == "font-size" else "spacing"
                verdict = mapping.length_ok(kind, vb or "0px", va or "0px")
            elif prop == "font-weight":
                for frm, to, did in mapping.lengths.get("font-weight", []):
                    if vb and va and float(vb) == frm and float(va) == to:
                        verdict = did
            if verdict == "same":
                continue
            item = {"sel": b["sel"], "tag": b["t"], "text": b.get("txt", ""), "component": " < ".join(b.get("rc", [])[:2]), "prop": prop, "before": vb, "after": va, "decision": verdict}
            (approved if verdict else unapproved).append(item)
    return {"screen": name, "paired": len(pairs), "removed": [{"sel": e["sel"], "tag": e["t"], "text": e.get("txt", "")} for e in removed], "added": [{"sel": e["sel"], "tag": e["t"], "text": e.get("txt", "")} for e in added], "layout": layout, "text": text, "approved": approved, "unapproved": unapproved, "ignored": ignored, "notes": notes}


def differing(results: list[dict]) -> dict[str, list[str]]:
    """Per screen, the selectors of elements that moved or changed style: after two runs of unchanged code,
    the elements that cannot be measured repeatably. Elements that appear or disappear between runs are not
    listed: they never fail a comparison, they are reported under Structure to be read by eye."""
    out = {}
    for r in results:
        sels = sorted({it["sel"] for it in r["layout"] + r["unapproved"] + r["approved"]})
        if sels:
            out[r["screen"]] = sels
    return out


def summarize(results: list[dict], mapping: Mapping, before_only: list[str], after_only: list[str]) -> str:
    lines = ["# Before/after comparison", ""]
    total_layout = sum(len(r["layout"]) for r in results)
    total_un = sum(len(r["unapproved"]) for r in results)
    total_ok = sum(len(r["approved"]) for r in results)
    verdict = "PASS" if not total_layout and not total_un else "FAIL"
    lines.append(f"**{verdict}**: {total_ok} approved style changes, {total_un} unapproved, {total_layout} layout changes across {len(results)} screens. Approved decisions in mapping: {', '.join(mapping.approved_ids) or 'none'}.")
    if before_only or after_only:
        lines.append(f"Unpaired snapshot files: before only {before_only or '-'}; after only {after_only or '-'}.")
    total_ignored = sum(len(r.get("ignored", [])) for r in results)
    if total_ignored:
        lines.append(f"Not checked: {total_ignored} elements listed as unstable (--ignore). Look at them by eye.")
    lines.append("")
    if mapping.warnings:
        lines.append(f"## Decisions not understood ({len(mapping.warnings)})")
        lines.append("")
        lines.append("Nothing was approved from these, so the changes they describe are listed as unapproved. For a decision you added, the format is in references/apply.md, *Decisions you add by hand*.")
        lines.append("")
        for w in mapping.warnings:
            lines.append(f"- {w}")
        lines.append("")
    for r in results:
        lines.append(f"## {r['screen']}: {r['paired']} elements paired, {len(r['removed'])} removed, {len(r['added'])} added" + (f", {len(r['ignored'])} not checked (unstable)" if r.get("ignored") else ""))
        lines.append("")
        for n in r.get("notes", []):
            lines.append(f"Note: {n}.")
            lines.append("")
        if r["layout"]:
            lines.append(f"### Layout changed ({len(r['layout'])})")
            for it in r["layout"][:25]:
                lines.append(f"- `{it['sel'][-80:]}` {it['component']} “{it['text'][:30]}”: {it['before']} → {it['after']}")
            if len(r["layout"]) > 25:
                lines.append(f"- ... {len(r['layout']) - 25} more")
            lines.append("")
        if r["unapproved"]:
            lines.append(f"### Unapproved style changes ({len(r['unapproved'])})")
            grouped = defaultdict(list)
            for it in r["unapproved"]:
                grouped[(it["prop"], it["before"], it["after"])].append(it)
            for (prop, b, a), items in sorted(grouped.items(), key=lambda kv: -len(kv[1]))[:30]:
                where = "; ".join(f"{it['component'] or it['tag']} “{it['text'][:20]}”" if it["text"] else (it["component"] or it["tag"]) for it in items[:3])
                lines.append(f"- {prop}: `{b}` → `{a}` ({len(items)}×: {where})")
            lines.append("")
        if r["approved"]:
            grouped = defaultdict(int)
            for it in r["approved"]:
                grouped[(it["decision"], it["prop"], it["before"], it["after"])] += 1
            lines.append(f"### Approved changes ({len(r['approved'])})")
            for (did, prop, b, a), n in sorted(grouped.items(), key=lambda kv: -kv[1])[:30]:
                lines.append(f"- {did} {prop}: `{b}` → `{a}` ({n}×)")
            lines.append("")
        if r["text"]:
            lines.append(f"### Text changed ({len(r['text'])})")
            for it in r["text"][:10]:
                lines.append(f"- `{it['sel'][-60:]}`: “{it['before'][:30]}” → “{it['after'][:30]}”")
            lines.append("")
        if r["removed"] or r["added"]:
            lines.append(f"### Structure: {len(r['removed'])} removed, {len(r['added'])} added (DOM changed; check these by eye)")
            for it in r["removed"][:8]:
                lines.append(f"- removed <{it['tag']}> “{it['text'][:30]}” `{it['sel'][-60:]}`")
            for it in r["added"][:8]:
                lines.append(f"- added <{it['tag']}> “{it['text'][:30]}” `{it['sel'][-60:]}`")
            lines.append("")
    return "\n".join(lines) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Compare before/after design-catalog snapshots.")
    ap.add_argument("before")
    ap.add_argument("after")
    ap.add_argument("--mapping", default=None, help="proposals.json with approved decisions")
    ap.add_argument("--all-approved", action="store_true", help="treat every decision not explicitly rejected as approved")
    ap.add_argument("--tolerance", type=float, default=1.0, help="px tolerance for layout boxes (default 1)")
    ap.add_argument("--out", default=None, help="write the Markdown report here (default: print)")
    ap.add_argument("--json", default=None, help="also write machine-readable results")
    ap.add_argument("--write-unstable", default=None, metavar="FILE", help="after comparing two runs of unchanged code: write the elements that differ anyway to FILE")
    ap.add_argument("--ignore", default=None, metavar="FILE", help="do not check the elements listed in FILE (written by --write-unstable)")
    args = ap.parse_args(argv)
    before, after = load(args.before), load(args.after)
    if not before or not after:
        print("no snapshots found in one of the folders", file=sys.stderr)
        return 2
    proposals = None
    if args.mapping:
        try:
            with open(args.mapping, encoding="utf-8") as fh:
                proposals = json.load(fh)
        except (OSError, ValueError) as e:
            print(f"cannot read --mapping {args.mapping}: {e}", file=sys.stderr)
            return 2
    mapping = Mapping(proposals, args.all_approved)
    for w in mapping.warnings:
        print(f"warning: {w}", file=sys.stderr)
    ignore: dict = {}
    if args.ignore:
        try:
            with open(args.ignore, encoding="utf-8") as fh:
                ignore = json.load(fh)
        except (OSError, ValueError) as e:
            print(f"cannot read --ignore {args.ignore}: {e}", file=sys.stderr)
            return 2
    common = sorted(set(before) & set(after))
    results = [compare_screen(n, before[n], after[n], mapping, args.tolerance, frozenset(ignore.get(n, []))) for n in common]
    if args.write_unstable:
        unstable = differing(results)
        with open(args.write_unstable, "w", encoding="utf-8") as fh:
            json.dump(unstable, fh, indent=1)
        print(f"{sum(len(v) for v in unstable.values())} unstable elements on {len(unstable)} screens written to {args.write_unstable}")
    md = summarize(results, mapping, sorted(set(before) - set(after)), sorted(set(after) - set(before)))
    if args.out:
        with open(args.out, "w", encoding="utf-8") as fh:
            fh.write(md)
        print(md.splitlines()[2])
        print(f"report written to {args.out}")
    else:
        print(md)
    if args.json:
        with open(args.json, "w", encoding="utf-8") as fh:
            json.dump({"screens": results, "approved_ids": mapping.approved_ids, "warnings": mapping.warnings}, fh, indent=1)
    failed = any(r["layout"] or r["unapproved"] for r in results)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
