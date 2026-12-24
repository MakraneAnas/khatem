/** The pattern page: the drawing, to recolour and export, and its passport. */
import type { Pattern, Rec } from "./draw";
import { NOT_LOADED } from "./files";
import { LIBRARY, count, esc, fileName } from "./html";
import { workbench } from "./make";
import { kept } from "./offline";
import { mapSvg, recordsTable, timelineSvg } from "./passport";

let land: Promise<number[][]> | undefined;
const loadLand = (): Promise<number[][]> => land ??= fetch(LIBRARY + "map.json")
  .then(r => r.ok ? r.json() : { land: [] }).then(d => d.land ?? []).catch(() => { land = undefined; return []; });

/** From the pack once it's on this phone, which needs no signal, and from the library otherwise. */
export async function loadPattern(id: string): Promise<Pattern> {
  const mine = await kept(id);
  if (mine) return mine;
  const r = await fetch(`${LIBRARY}p/${fileName(id)}.json`).catch(() => { throw new Error("This drawing isn't saved yet. Open it once with a connection."); });
  if (!r.ok && r.status !== 404) throw new Error(NOT_LOADED);
  const p: Pattern | null = r.ok ? await r.json().catch(e => {   // some hosts answer any address with a page of their own
    if (e instanceof SyntaxError) return null;
    throw new Error(NOT_LOADED);
  }) : null;
  if (!p) throw new Error(`The library has no pattern with the id ${id}.`);
  return p;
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
  const placedOnMap = p.records.filter(r => r.at).length;
  const facts = [p.id, p.symmetry ? `symmetry ${p.symmetry}` : "", stars(p.stars), p.regions.join(", ")].filter(Boolean);
  root.innerHTML = `
    ${back}
    <h1 tabindex="-1">${esc(p.title)}</h1>
    <p class="facts">${facts.map(esc).join(" · ")}</p>
    <div class="workbench"></div>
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
  workbench(root.querySelector<HTMLElement>(".workbench")!, p);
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
