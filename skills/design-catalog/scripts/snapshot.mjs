#!/usr/bin/env node
// design-catalog: snapshot pages of a running app with Playwright or Puppeteer, if either is installed.
//
//   node snapshot.mjs --base http://localhost:3000 --paths / /tasks /settings [options]
//   node snapshot.mjs --base http://localhost:3000 --steps .design-catalog/screens.json [options]
//
// Options
//   --paths-file <file>     one path per line (lines starting with # ignored); may be combined with --paths
//   --steps <file>          JSON file of screens reached by steps (click, type, wait, ...): opened dialogs,
//                           later steps of a form, signed-in pages. Format below. Re-run the same file for
//                           every re-measure. May be combined with --paths.
//   --check                 with --steps: validate the file, print the plan, and exit without a browser
//   --out <dir>             default .design-catalog/snapshots
//   --viewport WxH          repeatable; default 1280x800 (a screen in the steps file may set its own)
//   --scheme light|dark     repeatable; emulates prefers-color-scheme; default: the app's own
//   --dark-class <name>     also set this class on <html> when --scheme dark (e.g. "dark")
//   --storage-state <file>  Playwright storage state (cookies/localStorage) for a logged-in session
//   --cookie name=value     repeatable; set on the base URL's domain
//   --screenshot            also save a PNG next to each snapshot
//   --open <path>::<sel>    repeatable; after snapshotting <path>, click <sel> (a CSS selector for a dialog,
//                           sheet or popover trigger), wait, and snapshot only the opened dialog
//                           ([role=dialog], [role=alertdialog], dialog[open]) as <name>__open-<n>; then Escape
//   --wait <ms>             extra settle time after load and before each snapshot (default 600)
//   --keep-motion           do not emulate prefers-reduced-motion: reduce. It is emulated by default so two
//                           runs of the same code measure the same; the collector also settles animations.
//   --headed                show the browser
//   --driver <dir>          a folder whose node_modules holds playwright or puppeteer, when the app has none
//                           (looked up there first, then in the current project, this script's folder and $HOME)
//   --help                  print this text
//   --browser <path>        browser executable to launch (puppeteer-core and playwright-core ship none;
//                           without this, puppeteer-core uses the installed Chrome)
//
// Steps file
//   { "screens": [ { "name": "settings-delete", "viewport": "1280x800", "steps": [ ... ] } ] }
//   `viewport` is optional: one "WxH" or a list of them; without it the --viewport values apply.
//   Each step is an object with one of these keys:
//     { "goto": "/settings" }                          path on --base, or a full URL
//     { "setCookie": { "name": "dev_user", "value": "maya" } }   or "dev_user=maya"; set before the next goto
//     { "click": "button[data-delete]" }               a CSS selector, or { "text": "Delete my shape" } for the
//                                                      visible button, link or tab with exactly that text
//                                                      (add "contains": true to match part of it). When several
//                                                      match, the step fails unless "nth" says which (from 1)
//     { "type": { "selector": "input[name=email]", "text": "maya@example.com" } }   replaces what is there
//     { "press": "Escape" }                            a key
//     { "hover": "a.primary" }                         a CSS selector or { "text": ... }
//     { "wait": 400 }                                  milliseconds, or a CSS selector to wait for (visible)
//     { "snapshot": "settings-delete-dialog" }         or { "label": ..., "fullPage": false, "filter": "dialog" };
//                                                      focus is dropped first unless "keepFocus": true
//   A snapshot is saved as <label>__<width>[__dark].json. `filter` collects only that part of the page:
//   "dialog" for the open dialog, or any CSS selector. `fullPage` is for the screenshot (default true, false
//   with a filter). A step that fails stops its screen: nothing is snapshotted in a state it did not reach.
//
// Resolution order: playwright, playwright-core, puppeteer, puppeteer-core, from the current project
// first, then globally. When none is available it exits 2 with instructions for the receiver flow.
// Standard library plus whichever browser driver the project already has; nothing is installed.

import fs from "node:fs";
import path from "node:path";
import { createRequire } from "node:module";
import { fileURLToPath } from "node:url";

const here = path.dirname(fileURLToPath(import.meta.url));
const args = process.argv.slice(2);
const flags = {};
const lists = { "--paths": [], "--viewport": [], "--scheme": [], "--cookie": [], "--open": [] };
for (let i = 0; i < args.length; i++) {
  const a = args[i];
  if (a in lists) { while (args[i + 1] && !args[i + 1].startsWith("--")) lists[a].push(args[++i]); continue; }
  if (a.startsWith("--")) { const next = args[i + 1]; if (next && !next.startsWith("--")) { flags[a] = next; i++; } else flags[a] = true; }
}

if (flags["--help"] || flags["-h"] || args.includes("-h")) {
  const src = fs.readFileSync(fileURLToPath(import.meta.url), "utf8").split("\n");
  console.log(src.slice(1, src.findIndex((l, i) => i > 0 && !l.startsWith("//"))).map((l) => l.replace(/^\/\/ ?/, "")).join("\n"));
  process.exit(0);
}

const DIALOG = "[role=dialog], [role=alertdialog], dialog[open]";
const STEP_KEYS = ["goto", "setCookie", "click", "type", "press", "hover", "wait", "snapshot"];
const parseViewport = (v) => { const m = /^(\d+)x(\d+)$/.exec(String(v).trim()); return m ? { width: Number(m[1]), height: Number(m[2]) } : null; };
const isTarget = (v) => (typeof v === "string" && v.trim() !== "") || (v && typeof v === "object" && ((typeof v.text === "string" && v.text !== "") || (typeof v.selector === "string" && v.selector !== "")));
const cookieOf = (v) => {
  if (typeof v === "string") { const i = v.indexOf("="); return i > 0 ? { name: v.slice(0, i), value: v.slice(i + 1) } : null; }
  return v && typeof v === "object" && typeof v.name === "string" && v.name && v.value !== undefined ? { ...v, value: String(v.value) } : null;
};

// Read a steps file into a list of screens, each with parsed viewports and checked steps. Every problem is
// collected and reported together, with the screen and step it is in.
const loadSteps = (file) => {
  const errors = [];
  let data;
  try { data = JSON.parse(fs.readFileSync(file, "utf8")); } catch (e) { return { errors: [`cannot read ${file}: ${e.message}`], screens: [] }; }
  const list = Array.isArray(data) ? data : data && data.screens;
  if (!Array.isArray(list) || !list.length) return { errors: [`${file}: expected { "screens": [ { "name": ..., "steps": [...] } ] }`], screens: [] };
  const screens = [];
  const labels = new Set();
  list.forEach((sc, si) => {
    const where = `screen ${si + 1}${sc && sc.name ? ` (${sc.name})` : ""}`;
    if (!sc || typeof sc !== "object" || !Array.isArray(sc.steps) || !sc.steps.length) { errors.push(`${where}: needs "steps", a list with at least one step`); return; }
    let vps = null;
    if (sc.viewport !== undefined) {
      vps = (Array.isArray(sc.viewport) ? sc.viewport : [sc.viewport]).map(parseViewport);
      if (!vps.length || vps.includes(null)) { errors.push(`${where}: "viewport" must be "WxH" (for example "390x844") or a list of them`); vps = null; }
    }
    let snaps = 0;
    let went = false;
    sc.steps.forEach((st, ti) => {
      const at = `${where}, step ${ti + 1}`;
      const keys = st && typeof st === "object" ? Object.keys(st).filter((k) => STEP_KEYS.includes(k)) : [];
      if (keys.length !== 1) { errors.push(`${at}: needs exactly one of ${STEP_KEYS.join(", ")}; got ${JSON.stringify(st)}`); return; }
      const k = keys[0];
      const v = st[k];
      if (k === "goto") { if (typeof v !== "string" || !v) errors.push(`${at}: "goto" takes a path such as "/settings"`); went = true; }
      else if (k === "setCookie") { if (!cookieOf(v)) errors.push(`${at}: "setCookie" takes { "name": ..., "value": ... } or "name=value"`); }
      else if (k === "click" || k === "hover") {
        if (!isTarget(v)) errors.push(`${at}: "${k}" takes a CSS selector or { "text": "..." }`);
        else if (v && typeof v === "object" && v.nth !== undefined && !(Number.isInteger(v.nth) && v.nth >= 1)) errors.push(`${at}: "nth" must be a whole number from 1 (which of several elements with that text, in page order)`);
      }
      else if (k === "type") { if (!v || typeof v !== "object" || typeof v.selector !== "string" || !v.selector || typeof v.text !== "string") errors.push(`${at}: "type" takes { "selector": "...", "text": "..." }`); }
      else if (k === "press") { if (typeof v !== "string" || !v) errors.push(`${at}: "press" takes a key name such as "Escape"`); }
      else if (k === "wait") { if (!(typeof v === "number" && v >= 0) && !(typeof v === "string" && v)) errors.push(`${at}: "wait" takes milliseconds or a CSS selector`); }
      else if (k === "snapshot") {
        const label = typeof v === "string" ? v : v && v.label;
        if (typeof label !== "string" || !/^[\w.-]+$/.test(label)) errors.push(`${at}: "snapshot" takes a label (letters, digits, - _ .) or { "label": ..., "fullPage": ..., "filter": ... }`);
        else if (labels.has(label)) errors.push(`${at}: the label "${label}" is used twice; each snapshot needs its own`);
        else labels.add(label);
        if (!went) errors.push(`${at}: snapshot before any "goto"`);
        snaps++;
      }
      if (k !== "goto" && k !== "setCookie" && k !== "wait" && !went) { if (k !== "snapshot") errors.push(`${at}: "${k}" before any "goto"`); }
    });
    if (!snaps) errors.push(`${where}: has no "snapshot" step, so it would measure nothing`);
    screens.push({ name: sc.name || `screen-${si + 1}`, viewports: vps, steps: sc.steps });
  });
  return { errors, screens };
};

const describeStep = (st) => {
  const k = STEP_KEYS.find((x) => x in st);
  const v = st[k];
  return `${k} ${typeof v === "object" ? JSON.stringify(v) : v}`;
};

let stepScreens = [];
if (flags["--steps"]) {
  if (flags["--steps"] === true) { console.error("--steps needs a file"); process.exit(1); }
  const { errors, screens } = loadSteps(flags["--steps"]);
  if (errors.length) { console.error(`${flags["--steps"]}: ${errors.length} problem${errors.length > 1 ? "s" : ""}\n` + errors.map((e) => "  - " + e).join("\n")); process.exit(1); }
  stepScreens = screens;
  if (flags["--check"]) {
    for (const sc of screens) {
      console.log(`${sc.name}${sc.viewports ? ` at ${sc.viewports.map((v) => `${v.width}x${v.height}`).join(", ")}` : ""}`);
      sc.steps.forEach((st, i) => console.log(`  ${i + 1}. ${describeStep(st)}`));
    }
    console.log(`\n${screens.length} screen${screens.length > 1 ? "s" : ""}, ${screens.reduce((n, s) => n + s.steps.filter((x) => "snapshot" in x).length, 0)} snapshots per viewport: the file is valid`);
    process.exit(0);
  }
} else if (flags["--check"]) { console.error("--check needs --steps <file>"); process.exit(1); }

const base = (flags["--base"] || "").replace(/\/$/, "");
if (!base || base === true) { console.error("--base <url> is required"); process.exit(1); }
let paths = lists["--paths"];
if (flags["--paths-file"]) paths = paths.concat(fs.readFileSync(flags["--paths-file"], "utf8").split(/\r?\n/).map((l) => l.trim()).filter((l) => l && !l.startsWith("#")));
if (!paths.length && !stepScreens.length) paths = ["/"];
const viewports = (lists["--viewport"].length ? lists["--viewport"] : ["1280x800"]).map((v) => { const vp = parseViewport(v); if (!vp) { console.error(`--viewport "${v}" must be WxH, for example 1280x800`); process.exit(1); } return vp; });
const schemes = lists["--scheme"].length ? lists["--scheme"] : [null];
const out = path.resolve(flags["--out"] || ".design-catalog/snapshots");
const wait = Number(flags["--wait"] || 600);
const reduceMotion = !flags["--keep-motion"];
fs.mkdirSync(out, { recursive: true });
const collector = fs.readFileSync(path.join(here, "collect-styles.js"), "utf8");
const cliCookies = lists["--cookie"].map(cookieOf).filter(Boolean);
const opens = [];
for (const o of lists["--open"]) {
  const i = o.indexOf("::");
  if (i < 0) { console.error(`--open "${o}" ignored: expected <path>::<selector>, e.g. "/settings::button.delete"`); continue; }
  const entry = { path: o.slice(0, i), selector: o.slice(i + 2) };
  if (!paths.includes(entry.path)) { console.error(`--open "${o}" ignored: ${entry.path} is not one of the --paths`); continue; }
  opens.push(entry);
}
// only a dialog the click opened: visible ones already on the page are marked first and left out
const markVisible = (d) => document.querySelectorAll(d).forEach((el) => { if (el.getClientRects().length && getComputedStyle(el).visibility !== "hidden") el.setAttribute("data-dc-before", ""); });
const markOpened = (d) => {
  const el = Array.from(document.querySelectorAll(d)).find((e) => !e.hasAttribute("data-dc-before") && e.getClientRects().length && getComputedStyle(e).visibility !== "hidden");
  if (el) el.setAttribute("data-dc-open", "");
  return !!el;
};
// the visible element a person would click for this text: the innermost button, link, tab or label whose
// text is exactly it (or contains it). Marked with an attribute so both drivers can click it the same way.
const markByText = ({ text, contains, nth }) => {
  document.querySelectorAll("[data-dc-target]").forEach((el) => el.removeAttribute("data-dc-target"));
  const norm = (s) => (s || "").replace(/\s+/g, " ").trim();
  const want = norm(text);
  const seen = (el) => el.getClientRects().length && getComputedStyle(el).visibility !== "hidden";
  const label = (el) => norm(el.innerText || el.textContent) || norm(el.getAttribute("aria-label")) || norm(el.value);
  const hit = (el) => { const t = label(el); return contains ? t.includes(want) : t === want; };
  const clickable = Array.from(document.querySelectorAll("button, a, [role=button], [role=tab], [role=menuitem], [role=option], [role=link], summary, label, input[type=submit], input[type=button]")).filter(seen);
  let found = clickable.filter(hit);
  if (!found.length) found = Array.from(document.querySelectorAll("body *")).filter((el) => seen(el) && hit(el));
  // innermost match: a card that contains the button also "contains" its text
  found = found.filter((el) => !found.some((o) => o !== el && el.contains(o)));
  // several matches and no "nth": mark nothing, so the caller can refuse to guess
  const pick = nth ? found[nth - 1] : found.length === 1 ? found[0] : null;
  if (pick) pick.setAttribute("data-dc-target", "");
  return found.length;
};

const tryRequire = (name) => {
  const extra = typeof flags["--driver"] === "string" ? [path.join(path.resolve(flags["--driver"]), "package.json")] : [];
  for (const from of [...extra, path.join(process.cwd(), "package.json"), import.meta.url]) {
    try { return createRequire(from)(name); } catch (e) { /* next */ }
  }
  try { return createRequire(path.join(process.env.HOME || "/", "package.json"))(name); } catch (e) { return null; }
};

const suffixFor = (vp, scheme) => "__" + vp.width + (scheme === "dark" ? "__dark" : "");
const fileNameFor = (p, vp, scheme) => (p.replace(/^\/+|\/+$/g, "").replace(/[^\w-]+/g, "-") || "home") + suffixFor(vp, scheme);

const pw = tryRequire("playwright") || tryRequire("playwright-core");
const ppFull = pw ? null : tryRequire("puppeteer");
const pp = pw ? null : ppFull || tryRequire("puppeteer-core");

if (!pw && !pp) {
  console.error(`No browser driver found (playwright, playwright-core, puppeteer or puppeteer-core) in this project, next to this script or in $HOME.
Nothing was installed. If one is installed elsewhere, pass --driver <folder that contains its node_modules>
(and --browser <path> for playwright-core or puppeteer-core). Otherwise use the receiver flow:
  1. node ${path.relative(process.cwd(), path.join(here, "receive.mjs"))} --out ${path.relative(process.cwd(), out)}
  2. Open each page in your browser tool at the viewport you want, with reduced motion emulated if the tool can,
     then evaluate the contents of ${path.relative(process.cwd(), path.join(here, "collect-styles.js"))} in the page. Each evaluation saves one file.${stepScreens.length ? `
     Follow the steps in ${flags["--steps"]} by hand for each screen, in the same order every time.` : ""}
  3. Stop the receiver with Ctrl-C.`);
  process.exit(2);
}
if (pp && flags["--storage-state"]) console.error("--storage-state is Playwright only and is ignored with Puppeteer; use --cookie or a setCookie step");

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const host = new URL(base).hostname;

// One page in a fresh browser context, so cookies set for one screen never leak into the next and a re-run
// starts from the same state. The two drivers differ only here.
const openSession = async (browser, vp, scheme) => {
  if (pw) {
    const ctx = await browser.newContext({ viewport: vp, colorScheme: scheme || undefined, reducedMotion: reduceMotion ? "reduce" : undefined, storageState: flags["--storage-state"] || undefined, deviceScaleFactor: 1 });
    const page = await ctx.newPage();
    return {
      page,
      goto: (url) => page.goto(url, { waitUntil: "networkidle", timeout: 45000 }),
      setCookies: (cs) => ctx.addCookies(cs.map((c) => ({ path: "/", domain: host, ...c }))),
      fill: (sel, text) => page.fill(sel, text),
      waitFor: (sel) => page.waitForSelector(sel, { state: "visible", timeout: 15000 }),
      close: () => ctx.close(),
    };
  }
  const make = browser.createBrowserContext || browser.createIncognitoBrowserContext;
  const ctx = make ? await make.call(browser) : null;
  const page = await (ctx || browser).newPage();
  await page.setViewport({ ...vp, deviceScaleFactor: 1 });
  const media = [];
  if (scheme) media.push({ name: "prefers-color-scheme", value: scheme });
  if (reduceMotion) media.push({ name: "prefers-reduced-motion", value: "reduce" });
  if (media.length) await page.emulateMediaFeatures(media);
  return {
    page,
    goto: (url) => page.goto(url, { waitUntil: "networkidle0", timeout: 45000 }),
    setCookies: (cs) => page.setCookie(...cs.map((c) => ({ path: "/", domain: host, ...c }))),
    fill: async (sel, text) => { await page.click(sel, { clickCount: 3 }); await page.keyboard.press("Backspace"); await page.type(sel, text); },
    waitFor: (sel) => page.waitForSelector(sel, { visible: true, timeout: 15000 }),
    close: async () => { if (ctx) await ctx.close(); else await page.close(); },
  };
};

const afterLoad = async (s, scheme) => {
  if (scheme === "dark" && flags["--dark-class"]) await s.page.evaluate((c) => document.documentElement.classList.add(c), flags["--dark-class"]);
  await sleep(wait);
};

// run the collector in the page and save what it returns; filter narrows it to one part of the page
const collect = async (s, label, { filter = null, fullPage = true } = {}) => {
  await s.page.evaluate((f) => { window.__dc = { endpoint: null, filter: f }; }, filter);
  const snap = JSON.parse(await s.page.evaluate(collector));
  if (snap.error) throw new Error(snap.error);
  snap.label = label;
  fs.writeFileSync(path.join(out, label + ".json"), JSON.stringify(snap));
  if (flags["--screenshot"]) await s.page.screenshot({ path: path.join(out, label + ".png"), fullPage });
  return snap;
};

// a CSS selector, or the selector of the element marked for { text }
const resolveTarget = async (s, target) => {
  if (typeof target === "string") return target;
  if (target.selector) return target.selector;
  let n = 0;
  for (let t = 0; t < 50 && !n; t++) { n = await s.page.evaluate(markByText, { text: target.text, contains: !!target.contains, nth: target.nth || 0 }); if (!n) await sleep(100); }
  if (!n) throw new Error(`nothing visible with the text "${target.text}"`);
  if (target.nth && target.nth > n) throw new Error(`"nth": ${target.nth} but only ${n} visible element${n > 1 ? "s have" : " has"} the text "${target.text}"`);
  if (n > 1 && !target.nth) throw new Error(`${n} visible elements have the text "${target.text}"; add "nth" (1 to ${n}, in page order) or use a selector`);
  return "[data-dc-target]";
};

// click or hover a target, on a page that holds still, brought to the middle of the viewport first: a driver
// scrolls just far enough to show it, which is where a fixed bottom bar or sticky header covers it
const act = async (s, what, target) => {
  const sel = await resolveTarget(s, target);
  const covered = await s.page.evaluate(({ q, still }) => {  // one argument: Playwright's evaluate takes no more
    // a looping animation that moves the layout moves the target between aiming and clicking: end the
    // animations that end, hold the ones that loop (the collector does the same before it measures)
    if (still) for (const a of document.getAnimations()) { try { a.finish(); } catch (e) { try { a.pause(); a.currentTime = 0; } catch (e2) {} } }
    const el = document.querySelector(q);
    if (!el) return null;
    el.scrollIntoView({ block: "center", inline: "center" });
    const r = el.getBoundingClientRect();
    const top = document.elementFromPoint(r.x + r.width / 2, r.y + r.height / 2);
    return top && top !== el && !el.contains(top) && !top.contains(el) ? `<${top.tagName.toLowerCase()}${top.id ? "#" + top.id : ""}${typeof top.className === "string" && top.className ? "." + top.className.trim().split(/\s+/)[0] : ""}>` : null;
  }, { q: sel, still: reduceMotion });
  if (covered) throw new Error(`${typeof target === "string" ? target : JSON.stringify(target)} is covered by ${covered}, so a ${what} would land on that instead`);
  await s.page[what](sel);
};

// open each trigger listed for this path and snapshot only the dialog it opens
const snapshotOpened = async (s, p, name, results) => {
  let n = 0;
  for (const o of opens.filter((x) => x.path === p)) {
    const label = `${name}__open-${++n}`;
    try {
      await s.page.evaluate(markVisible, DIALOG);
      await act(s, "click", o.selector);
      let opened = false;
      for (let t = 0; t < 50 && !opened; t++) { opened = await s.page.evaluate(markOpened, DIALOG); if (!opened) await sleep(100); }
      if (!opened) throw new Error("no new dialog appeared within 5s");
      await sleep(wait);
      const snap = await collect(s, label, { filter: "[data-dc-open]", fullPage: false });
      results.push({ name: label, elements: snap.elements.length, ok: true });
      console.log(`${label}: ${snap.elements.length} elements (opened ${o.selector})`);
    } catch (e) {
      results.push({ name: label, ok: false, error: e.message });
      console.error(`${label}: FAILED to open ${o.selector}: ${e.message.split("\n")[0]}`);
    } finally {
      // close whatever opened, even after a failure, so the next trigger starts from the plain page
      try {
        await s.page.keyboard.press("Escape");
        await sleep(300);
        await s.page.evaluate(() => document.querySelectorAll("[data-dc-before], [data-dc-open]").forEach((el) => { el.removeAttribute("data-dc-before"); el.removeAttribute("data-dc-open"); }));
      } catch (e) { /* page gone: nothing to clean */ }
    }
  }
};

// one screen of the steps file, at one viewport: every step in order, stopping at the first that fails
const runScreen = async (browser, sc, vp, scheme, results) => {
  const s = await openSession(browser, vp, scheme);
  const pending = sc.steps.filter((st) => "snapshot" in st).map((st) => (typeof st.snapshot === "string" ? st.snapshot : st.snapshot.label) + suffixFor(vp, scheme));
  let i = 0;
  try {
    if (cliCookies.length) await s.setCookies(cliCookies);
    for (; i < sc.steps.length; i++) {
      const st = sc.steps[i];
      if ("goto" in st) { await s.goto(/^https?:/.test(st.goto) ? st.goto : base + st.goto); await afterLoad(s, scheme); }
      else if ("setCookie" in st) await s.setCookies([cookieOf(st.setCookie)]);
      else if ("click" in st) await act(s, "click", st.click);
      else if ("hover" in st) await act(s, "hover", st.hover);
      else if ("type" in st) await s.fill(st.type.selector, st.type.text);
      else if ("press" in st) await s.page.keyboard.press(st.press);
      else if ("wait" in st) { if (typeof st.wait === "number") await sleep(st.wait); else await s.waitFor(st.wait); }
      else if ("snapshot" in st) {
        const o = typeof st.snapshot === "string" ? { label: st.snapshot } : st.snapshot;
        const label = pending.shift();
        const filter = o.filter === "dialog" ? DIALOG : o.filter || null;
        // a field that was typed into stays focused and would be measured with its focus ring: the resting
        // state is wanted unless the step asks for the focus ("keepFocus": true)
        if (!o.keepFocus) await s.page.evaluate(() => { const a = document.activeElement; if (a && a !== document.body && !a.closest("[role=dialog], [role=alertdialog], dialog[open]")) a.blur(); });
        await sleep(wait);
        const snap = await collect(s, label, { filter, fullPage: o.fullPage !== undefined ? !!o.fullPage : !filter });
        results.push({ name: label, elements: snap.elements.length, ok: true });
        console.log(`${label}: ${snap.elements.length} elements`);
      }
    }
  } catch (e) {
    const why = `${sc.name}, step ${i + 1} (${describeStep(sc.steps[i])}): ${e.message.split("\n")[0]}`;
    console.error(`FAILED ${why}`);
    // every snapshot this screen still owed is a failure, so a missing state is never mistaken for a pass
    for (const label of pending) results.push({ name: label, ok: false, error: why });
    if (!pending.length) results.push({ name: sc.name, ok: false, error: why });
  } finally {
    await s.close();
  }
};

const run = async () => {
  const results = [];
  // puppeteer-core ships no browser: use the one named with --browser, else the installed Chrome
  const launch = { headless: !flags["--headed"] };
  if (typeof flags["--browser"] === "string") launch.executablePath = flags["--browser"];
  else if (pp && !ppFull) launch.channel = "chrome";
  const browser = pw ? await pw.chromium.launch(launch) : await pp.launch(launch);
  try {
    for (const scheme of schemes) {
      for (const vp of paths.length ? viewports : []) {
        const s = await openSession(browser, vp, scheme);
        if (cliCookies.length) await s.setCookies(cliCookies);
        for (const p of paths) {
          const name = fileNameFor(p, vp, scheme);
          try {
            await s.goto(base + p);
            await afterLoad(s, scheme);
            const snap = await collect(s, name);
            results.push({ name, elements: snap.elements.length, ok: true });
            console.log(`${name}: ${snap.elements.length} elements`);
            await snapshotOpened(s, p, name, results);
          } catch (e) {
            results.push({ name, ok: false, error: e.message });
            console.error(`${name}: FAILED ${e.message.split("\n")[0]}`);
          }
        }
        await s.close();
      }
      for (const sc of stepScreens) for (const vp of sc.viewports || viewports) await runScreen(browser, sc, vp, scheme, results);
    }
  } finally {
    await browser.close();
  }
  const failed = results.filter((r) => !r.ok);
  console.log(`\n${results.length - failed.length}/${results.length} snapshots written to ${path.relative(process.cwd(), out)}${failed.length ? `; ${failed.length} failed: ${failed.map((r) => r.name).join(", ")}` : ""}`);
  process.exit(failed.length ? 1 : 0);
};

run().catch((e) => { console.error(e); process.exit(1); });
