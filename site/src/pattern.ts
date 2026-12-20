/** The pattern page: the drawing repeated to fill its frame, and its passport. */
import { bounds, svg, type Box, type Pattern, type Rec } from "./draw";
import { MAX_TILES, download, exportName, exportSvg, tileCount } from "./export";
import { LIBRARY, count, esc, fileName } from "./html";
import { kept } from "./offline";
import { mapSvg, recordsTable, timelineSvg } from "./passport";

/** At most about this many tiles in the page's frame, so a cell of thousands of tiles still draws quickly. */
const VIEW_TILES = 20000;

let land: Promise<number[][]> | undefined;
const loadLand = (): Promise<number[][]> => land ??= fetch(LIBRARY + "map.json")
  .then(r => r.ok ? r.json() : { land: [] }).then(d => d.land ?? []).catch(() => { land = undefined; return []; });

/** From the pack once it's on this phone, which needs no signal, and from the library otherwise. */
export async function loadPattern(id: string): Promise<Pattern> {
  let p = await kept(id);
  if (!p) try {
    const r = await fetch(`${LIBRARY}p/${fileName(id)}.json`);
    if (r.ok) p = await r.json();
  } catch (e) {
    if (!(e instanceof SyntaxError)) throw new Error("This drawing isn't saved yet. Open it once with a connection.");
  }
  if (!p) throw new Error(`The library has no pattern with the id ${id}.`);
  return p;
}

/** The frame and the cell size: a few repeats across for a pattern that repeats; a drawing fitted with a margin. The
 * page's own frame, or one of `w` by `h` with that many repeats across and at most about that many tiles. */
export function view(p: Pattern, o?: { w: number, h: number, across: number, tiles: number }): { box: Box, cell: number } {
  const { w, across, tiles } = o ?? { w: 1200, across: 3.5, tiles: VIEW_TILES }, margin = w / 30;
  if (p.kind === "repeats" && p.cell.length === 2) {
    const [a, b] = p.cell, area = Math.abs(a[0] * b[1] - a[1] * b[0]) || 1, h = o?.h ?? 600;
    const cell = Math.max(w / (across * Math.max(1, Math.hypot(b[0], b[1]))), Math.sqrt(p.tiles.length * w * h / (tiles * area)));
    return { box: { w, h }, cell };
  }
  const [x0, y0, x1, y1] = bounds(p.tiles), dw = Math.max(x1 - x0, 1e-9), dh = Math.max(y1 - y0, 1e-9);
  const h = o?.h ?? Math.round(Math.min(1000, Math.max(360, w * dh / dw)));
  return { box: { w, h }, cell: Math.min((w - margin) / dw, (h - margin) / dh) * Math.max(dw, dh) };
}

function stars(s: number[]): string {
  if (s.length === 0) return "No stars";
  const n = s.map(String);
  return (n.length === 1 ? n[0] : `${n.slice(0, -1).join(", ")} and ${n[n.length - 1]}`) + "-pointed stars";
}

/** `matches` says the page was opened from the matches, so the way back leads there. */
export async function patternPage(root: HTMLElement, id: string, current: () => boolean, matches: boolean): Promise<void> {
  const back = `<p class="back">${matches ? `<a href="#/matches">Back to the matches</a>` : `<a href="#/browse">All patterns</a>`}</p>`;
  root.innerHTML = `${back}<p class="empty">Loading ${esc(id)}…</p>`;
  let p: Pattern, map: number[][];
  try { [p, map] = await Promise.all([loadPattern(id), loadLand()]); } catch (e) {
    if (!current()) return;
    document.title = "This pattern can't be shown: Khatem";
    root.innerHTML = `${back}<h1 tabindex="-1">This pattern can't be shown</h1><p class="error">${esc(e instanceof Error ? e.message : String(e))}</p>`;
    return;
  }
  if (!current()) return;
  document.title = `${p.title}: Khatem`;
  const { box, cell } = view(p), placedOnMap = p.records.filter(r => r.at).length;
  const facts = [p.id, p.symmetry ? `symmetry ${p.symmetry}` : "", stars(p.stars), p.regions.join(", ")].filter(Boolean);
  root.innerHTML = `
    ${back}
    <h1 tabindex="-1">${esc(p.title)}</h1>
    <p class="facts">${facts.map(esc).join(" · ")}</p>
    <figure class="drawing">${svg(p, box, cell)}
      <figcaption>${p.kind === "repeats" ? "Repeated to fill the frame." : "Shown as drawn: this drawing doesn't repeat."}</figcaption></figure>
    <form class="export">
      <label>Width (cm) <input name="w" type="number" min="1" step="any" value="30" required></label>
      <label>Height (cm) <input name="h" type="number" min="1" step="any" value="20" required></label>
      ${p.kind === "repeats" ? `<label>Repeat size (cm) <input name="c" type="number" min="0.1" step="any" value="10" required></label>` : ""}
      <button type="submit">SVG</button>
      <p class="hint" role="status"></p>
    </form>
    <section class="passport">
      <h2>Passport</h2>
      <p class="note">A mark is a place where the catalogue records this exact pattern. The date is usually the building's.</p>
      <p class="counts">${p.records.length === 0 ? "No record." : `${count(p.records.length)} ${p.records.length === 1 ? "record" : "records"}, ${count(placedOnMap)} on the map.`}</p>
      <div class="where">${mapSvg(p.records, map)}</div>
      <div class="when"></div>
      ${recordsTable(p.records)}
    </section>
    <p class="source"><a href="${esc(p.page)}" rel="noreferrer">Its page in the Tiling Database</a></p>`;
  fitTimeline(root.querySelector<HTMLElement>(".when")!, p.records);
  exportPanel(root.querySelector<HTMLFormElement>("form.export")!, p);
}

/** The timeline at its box's own width, drawn again when that changes, as when a phone is turned. */
function fitTimeline(box: HTMLElement, records: Rec[]): void {
  let drawn = 0;
  const draw = () => {
    const width = Math.round(box.clientWidth);
    if (width === 0 || width === drawn) return;
    drawn = width;
    box.innerHTML = timelineSvg(records, width);
  };
  draw();
  new ResizeObserver(draw).observe(box);
}

/** Width and height in cm, the repeat size in cm, and [ SVG ]: the file is made and saved in the browser. */
function exportPanel(form: HTMLFormElement, p: Pattern): void {
  const hint = form.querySelector<HTMLElement>(".hint")!, button = form.querySelector("button")!;
  const size = () => {
    const v = (name: string) => Number(form.querySelector<HTMLInputElement>(`[name=${name}]`)?.value ?? 1) * 10;
    return { widthMm: v("w"), heightMm: v("h"), cellMm: v("c") };
  };
  const check = () => {
    try {
      const { n, about } = tileCount(p, size());
      button.disabled = n > MAX_TILES;
      hint.textContent = n > MAX_TILES
        ? `This would hold ${about ? "about " : ""}${count(n)} tiles, over the ${count(MAX_TILES)} a file may hold: make the tiles bigger or the rectangle smaller.`
        : `${count(n)} tiles${p.kind === "repeats" ? "" : ", the drawing fitted into the rectangle"}. The file carries the credit and the licence.`;
    } catch (e) { button.disabled = true; hint.textContent = e instanceof Error ? e.message : String(e); }
  };
  form.addEventListener("input", check);
  form.addEventListener("submit", e => {
    e.preventDefault();
    try { download(exportName(p.id), exportSvg(p, size())); hint.textContent = `Saved ${exportName(p.id)}.`; }
    catch (err) { hint.textContent = err instanceof Error ? err.message : String(err); }
  });
  check();
}
