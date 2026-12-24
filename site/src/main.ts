/** The page's frame, and which of its pages shows: the address's hash says. */
import "@fontsource-variable/bricolage-grotesque";
import "./style.css";
import { browsePage } from "./browse";
import { framingPage } from "./framing";
import { homePage } from "./home";
import { howPage } from "./how";
import { CREDIT, LICENCE, esc } from "./html";
import { matchesPage, verdict } from "./matches";
import { isolate, ready } from "./offline";
import { patternPage } from "./pattern";
import { Recogniser, type Answer } from "./recognise";
import { arrive, hashOf, route, type Route } from "./router";
import { savedPage } from "./saved";
import { shot, start, type Sample, type Shot } from "./shot";

type Page = Route["page"];
const PAGES: Page[] = ["home", "browse", "photo", "matches", "pattern", "saved", "how"];
const MENU: [Page, string][] = [["browse", "Browse"], ["saved", "Saved"], ["how", "How well it works"]];

document.getElementById("app")!.innerHTML = `
  <header class="top"><a class="name" href="#/">Khatem</a>
    <span class="tag">Geometric patterns of the Mediterranean world, from the Tiling Database</span>
    <nav class="menu" aria-label="Pages">${MENU.map(([p, name]) => `<a href="#/${p}">${name}</a>`).join("")}</nav></header>
  <main>${PAGES.map(p => `<section id="${p}" hidden></section>`).join("")}</main>
  <footer class="credit">Drawings and records: ${esc(CREDIT.replace(", CC BY-NC-SA 2.0", ""))},
    <a href="${LICENCE}" rel="license">CC BY-NC-SA 2.0</a>. No commercial use. Share alike.</footer>`;

const box = (p: Page): HTMLElement => document.getElementById(p)!;
let on: Page | null = null, visit = 0, recogniser: Recogniser | undefined, framed: Shot | null = null, matched: Answer | null = null;
const left = new Map<Page, number>();   // how far down each page was when it was left
const filled = new Set<Page>();

/** Home, browse and how are filled once and kept, so coming back finds them as they were. */
async function once(p: Page, fill: (root: HTMLElement) => Promise<void>): Promise<void> {
  if (filled.has(p)) return;
  filled.add(p);
  try { await fill(box(p)); } catch (e) { filled.delete(p); throw e; }
}

async function draw(r: Route, before: Page | null, current: () => boolean): Promise<void> {
  if (r.page === "home") { document.title = "Khatem: which pattern is this?"; return once("home", async root => homePage(root, open)); }
  if (r.page === "browse") { document.title = "All patterns: Khatem"; return once("browse", browsePage); }
  if (r.page === "how") { document.title = "How well it works: Khatem"; return once("how", howPage); }
  if (r.page === "saved") { document.title = "Saved walls: Khatem"; return savedPage(box("saved")); }
  if (r.page === "pattern") return patternPage(box("pattern"), r.id, current, before === "matches");
  const now = shot.now!;
  if (r.page === "photo") {
    document.title = "Frame one pattern: Khatem";
    if (framed === now) return;   // kept as it was, its search too
    framed = now;
    framingPage(box("photo"), now, recogniser!, () => { if (on === "photo") location.hash = hashOf({ page: "matches" }); });
  } else {
    document.title = `${verdict(now.answer!).title}: Khatem`;
    if (matched === now.answer) return;   // back from a drawing: as they were
    matched = now.answer; left.delete("matches");
    matchesPage(box("matches"), now);
  }
}

/** A photo chosen on Home: opened, then shown on the frame page. */
async function open(photo: Blob, sample: Sample | null): Promise<void> {
  const mine = visit, size = await (recogniser ??= new Recogniser(undefined, undefined, ready())).open(photo);
  start(photo, size, sample);
  if (mine === visit) location.hash = hashOf({ page: "photo" });   // unless another page was opened meanwhile
  else if (on === "photo" || on === "matches") void show();        // which still showed the photo before
}

async function show(): Promise<void> {
  const asked = route(location.hash), r = arrive(asked, shot.now !== null, shot.now?.answer != null);
  const mine = ++visit, before = on, current = () => mine === visit;
  if (r.page !== asked.page) history.replaceState(null, "", hashOf(r));   // so that Back doesn't return there
  if (before) left.set(before, scrollY);
  if (before === "pattern") box(before).innerHTML = "";
  on = r.page;
  document.documentElement.dataset.page = on;
  for (const p of PAGES) box(p).hidden = p !== on;
  for (const a of document.querySelectorAll(".menu a")) a.setAttribute("aria-current", a.getAttribute("href") === `#/${on}` ? "page" : "false");
  scrollTo(0, 0);
  try { await draw(r, before, current); } catch (e) {
    if (current()) box(r.page).innerHTML = `<p class="error">${esc(e instanceof Error ? e.message : String(e))}</p>`;
  }
  if (!current()) return;
  if (left.has(r.page) && r.page !== "pattern" && r.page !== "photo") scrollTo(0, left.get(r.page)!);
  if (before) box(r.page).querySelector("h1")?.focus({ preventScroll: true });
}

history.scrollRestoration = "manual";   // each page keeps its own place
addEventListener("hashchange", show);
void show();
void ready().then(isolate);
