/** The pattern page: the drawing repeated to fill its frame, and its passport. */
import { bounds, svg, type Box, type Pattern } from "./draw";
import { LIBRARY, count, esc, fileName } from "./html";
import { mapSvg, recordsTable, timelineSvg } from "./passport";

/** At most about this many tiles in the page's frame, so a cell of thousands of tiles still draws quickly. */
const VIEW_TILES = 20000;

let land: Promise<number[][]> | undefined;
const loadLand = (): Promise<number[][]> => land ??= fetch(LIBRARY + "map.json")
  .then(r => r.ok ? r.json() : { land: [] }).then(d => d.land ?? []).catch(() => []);

export async function loadPattern(id: string): Promise<Pattern> {
  const r = await fetch(`${LIBRARY}p/${fileName(id)}.json`);
  const p = r.ok ? await r.json().catch(() => null) : null;
  if (!p) throw new Error(`The library has no pattern with the id ${id}.`);
  return p;
}

/** The frame and the cell size: a few repeats across for a pattern that repeats; a drawing fitted with a margin. */
export function view(p: Pattern): { box: Box, cell: number } {
  const w = 1200;
  if (p.kind === "repeats" && p.cell.length === 2) {
    const [a, b] = p.cell, area = Math.abs(a[0] * b[1] - a[1] * b[0]) || 1, h = 600;
    const cell = Math.max(w / (3.5 * Math.max(1, Math.hypot(b[0], b[1]))), Math.sqrt(p.tiles.length * w * h / (VIEW_TILES * area)));
    return { box: { w, h }, cell };
  }
  const [x0, y0, x1, y1] = bounds(p.tiles), dw = Math.max(x1 - x0, 1e-9), dh = Math.max(y1 - y0, 1e-9);
  const h = Math.round(Math.min(1000, Math.max(360, w * dh / dw)));
  return { box: { w, h }, cell: Math.min((w - 40) / dw, (h - 40) / dh) * Math.max(dw, dh) };
}

function stars(s: number[]): string {
  if (s.length === 0) return "No stars";
  const n = s.map(String);
  return (n.length === 1 ? n[0] : `${n.slice(0, -1).join(", ")} and ${n[n.length - 1]}`) + "-pointed stars";
}

export async function patternPage(root: HTMLElement, id: string, current: () => boolean): Promise<void> {
  root.innerHTML = `<p class="back"><a href="#/">All patterns</a></p><p class="empty">Loading ${esc(id)}…</p>`;
  const [p, map] = await Promise.all([loadPattern(id), loadLand()]);
  if (!current()) return;
  document.title = `${p.title}: Khatem`;
  const { box, cell } = view(p), placedOnMap = p.records.filter(r => r.at).length;
  const facts = [p.id, p.symmetry ? `symmetry ${p.symmetry}` : "", stars(p.stars), p.regions.join(", ")].filter(Boolean);
  root.innerHTML = `
    <p class="back"><a href="#/">All patterns</a></p>
    <h1>${esc(p.title)}</h1>
    <p class="facts">${facts.map(esc).join(" · ")}</p>
    <figure class="drawing">${svg(p, box, cell)}
      <figcaption>${p.kind === "repeats" ? "Repeated to fill the frame." : "Shown as drawn: this drawing doesn't repeat."}</figcaption></figure>
    <section class="passport">
      <h2>Passport</h2>
      <p class="note">A mark is a place where the catalogue records this exact pattern. The date is usually the building's.</p>
      <p class="counts">${p.records.length === 0 ? "No record." : `${count(p.records.length)} ${p.records.length === 1 ? "record" : "records"}, ${count(placedOnMap)} on the map.`}</p>
      <div class="where">${mapSvg(p.records, map)}</div>
      <div class="when">${timelineSvg(p.records)}</div>
      ${recordsTable(p.records)}
    </section>
    <p class="source"><a href="${esc(p.page)}" rel="noreferrer">Its page in the Tiling Database</a></p>`;
}
