/** The page's frame and its two pages, chosen by the address's hash. */
import "@fontsource-variable/bricolage-grotesque";
import "./style.css";
import { browsePage } from "./browse";
import { loadIndex, type Entry } from "./data";
import { CREDIT, LICENCE, esc } from "./html";
import { route } from "./router";

const app = document.getElementById("app")!;
app.innerHTML = `
  <header class="top"><a class="name" href="#/">Khatem</a>
    <span class="tag">Geometric patterns of the Mediterranean world, from the Tiling Database</span></header>
  <main><section id="browse"></section><section id="pattern" hidden></section></main>
  <footer class="credit">Drawings and records: ${esc(CREDIT.replace(", CC BY-NC-SA 2.0", ""))},
    <a href="${LICENCE}" rel="license">CC BY-NC-SA 2.0</a>. No commercial use. Share alike.</footer>`;

const browse = document.getElementById("browse")!, pattern = document.getElementById("pattern")!;
let index: Promise<Entry[]> | undefined, browseBuilt = false, browseScroll = 0, visit = 0;

const failed = (root: HTMLElement, e: unknown) =>
  root.innerHTML = `<p class="error">${esc(e instanceof Error ? e.message : String(e))}</p>`;

async function patternPage(root: HTMLElement, id: string, current: () => boolean): Promise<void> {
  if (current()) root.innerHTML = `<p><a href="#/">All patterns</a></p><h1>${esc(id)}</h1>`;
}

async function show(): Promise<void> {
  const r = route(location.hash), mine = ++visit;
  if (r.page === "browse") {
    pattern.hidden = true; pattern.innerHTML = ""; browse.hidden = false; document.title = "Khatem";
    if (!browseBuilt) {
      browseBuilt = true;
      try { browsePage(browse, await (index ??= loadIndex())); } catch (e) { browseBuilt = false; index = undefined; failed(browse, e); }
    }
    requestAnimationFrame(() => scrollTo(0, browseScroll));
  } else {
    if (!browse.hidden) browseScroll = scrollY;
    browse.hidden = true; pattern.hidden = false; scrollTo(0, 0);
    try { await patternPage(pattern, r.id, () => mine === visit); } catch (e) { if (mine === visit) failed(pattern, e); }
  }
}

addEventListener("hashchange", show);
show();
