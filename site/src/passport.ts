/** Where and when the catalogue records a pattern: the map, the timeline and the list. Records only: never where
 * a pattern was invented. */
import type { Rec } from "./draw";
import { esc } from "./html";

const COS36 = Math.cos(36 * Math.PI / 180);

/** The atlas's projection: x = lon·cos 36°·10, y = −lat·10. */
export const project = ([lat, lon]: [number, number]): [number, number] => [lon * COS36 * 10, -lat * 10];

const CULTURE: Record<string, string> = {
  Islamic: "isl", Roman: "rom", "Late Antique": "rom", Byzantine: "chr", Coptic: "chr", "medieval Italy": "chr",
};
const tone = (culture: string): string => CULTURE[culture] ?? "other";
const plural = (n: number, one: string): string => `${n} ${one}${n === 1 ? "" : "s"}`;
const years = (r: Rec): [number, number] | null =>
  r.years ? [Math.min(r.years[0], r.years[1]), Math.max(r.years[0], r.years[1])] : null;
const when = (y: [number, number]): string => y[0] === y[1] ? `${y[0]}` : `${y[0]} to ${y[1]}`;
const f = (v: number): string => String(Math.round(v * 10) / 10);

/**
 * The land, and one mark per distinct place with a point, its area growing with its count, coloured by the
 * culture most of its records name. Fitted to the marks, never narrower than the atlas's 190 projected units.
 */
export function mapSvg(records: Rec[], land: number[][]): string {
  const at = new Map<string, { xy: [number, number], recs: Rec[] }>();
  for (const r of records) {
    if (!r.at) continue;
    const key = r.at.join(",");
    if (!at.has(key)) at.set(key, { xy: project(r.at), recs: [] });
    at.get(key)!.recs.push(r);
  }
  if (at.size === 0) return `<p class="empty">No record has a place on the map.</p>`;
  const marks = [...at.values()];
  const xs = marks.map(m => m.xy[0]), ys = marks.map(m => m.xy[1]);
  const [x0, x1, y0, y1] = [Math.min(...xs), Math.max(...xs), Math.min(...ys), Math.max(...ys)];
  const pad = Math.max(20, 0.08 * Math.max(x1 - x0, y1 - y0));
  let w = Math.max(190, x1 - x0 + 2 * pad);
  const h = Math.max(y1 - y0 + 2 * pad, w * 0.5);
  if (h > w * 0.9) w = h / 0.9;
  const vx = (x0 + x1) / 2 - w / 2, vy = (y0 + y1) / 2 - h / 2;

  const paths: string[] = [];
  for (const flat of land) {
    const pts: [number, number][] = [];
    for (let k = 0; k + 1 < flat.length; k += 2) pts.push(project([flat[k + 1] / 100, flat[k] / 100]));
    const px = pts.map(p => p[0]), py = pts.map(p => p[1]);
    if (Math.max(...px) < vx || Math.min(...px) > vx + w || Math.max(...py) < vy || Math.min(...py) > vy + h) continue;
    paths.push("M" + pts.map(([x, y]) => `${f(x)} ${f(y)}`).join("L") + "Z");
  }
  const base = w / 90;
  const dots = marks.sort((a, b) => b.recs.length - a.recs.length).map(m => {
    const n = m.recs.length, r = Math.min(base * Math.sqrt(n), base * 4);
    const cultures = new Map<string, number>();
    for (const x of m.recs) cultures.set(x.culture, (cultures.get(x.culture) ?? 0) + 1);
    const main = [...cultures].sort((a, b) => b[1] - a[1])[0][0];
    const places = [...new Set(m.recs.map(x => x.place))].join("; ");
    return `<circle class="mark ${tone(main)}" cx="${f(m.xy[0])}" cy="${f(m.xy[1])}" r="${f(r)}">` +
      `<title>${esc(plural(n, "record"))}: ${esc(places)}</title></circle>`;
  });
  return `<svg class="map" viewBox="${f(vx)} ${f(vy)} ${f(w)} ${f(h)}" role="img" ` +
    `aria-label="${esc(`A map of ${plural(marks.length, "place")} where the catalogue records this pattern`)}">` +
    `<rect class="sea" x="${f(vx)}" y="${f(vy)}" width="${f(w)}" height="${f(h)}"/>` +
    `<path class="land" d="${paths.join("")}"/>${dots.join("")}</svg>`;
}

/**
 * Years 0 to 1900, as in the atlas, longer only if a record is later; one mark per dated record. W is the width it
 * will have on the page, in pixels, so the years read the same on a phone: only their spacing changes.
 */
export function timelineSvg(records: Rec[], W = 1000): string {
  const dated = records.map(r => ({ r, y: years(r) })).filter((d): d is { r: Rec, y: [number, number] } => d.y !== null);
  if (dated.length === 0) return `<p class="empty">No dated record.</p>`;
  const end = Math.max(1900, Math.ceil(Math.max(...dated.map(d => d.y[1])) / 50) * 50);
  const L = 20, R = 20, row = 18, x = (year: number) => L + year / end * (W - L - R);
  const lanes: number[] = [], bars: string[] = [];
  for (const { r, y } of [...dated].sort((a, b) => a.y[0] - b.y[0])) {
    const a = x(y[0]), b = Math.max(x(y[1]), a + 8);
    let lane = lanes.findIndex(last => last + 3 < a);
    if (lane < 0) { lane = lanes.length; lanes.push(b); } else lanes[lane] = b;
    bars.push(`<rect class="mark ${tone(r.culture)}" x="${f(a)}" y="${lane * row}" width="${f(b - a)}" height="14" rx="4">` +
      `<title>${esc(when(y))}: ${esc(r.place)}</title></rect>`);
  }
  const top = lanes.length * row + 4, ticks: string[] = [];
  const step = [200, 400, 500].find(s => x(s) - x(0) >= 40) ?? 1000;   // "1800" is about 30 pixels wide
  for (let t = 0; t <= end; t += step) {
    ticks.push(`<line x1="${f(x(t))}" x2="${f(x(t))}" y1="${top}" y2="${top + 5}"/>` +
      `<text x="${f(x(t))}" y="${top + 19}">${t}</text>`);
  }
  return `<svg class="timeline" viewBox="0 -4 ${W} ${top + 28}" role="img" ` +
    `aria-label="${esc(`A timeline of ${plural(dated.length, "dated record")}`)}">` +
    `<line class="axis" x1="${L}" x2="${W - R}" y1="${top}" y2="${top}"/>${ticks.join("")}${bars.join("")}</svg>`;
}

/** When, where and the culture, in the records' order; nothing when there is no record. */
export function recordsTable(records: Rec[]): string {
  if (records.length === 0) return "";
  const rows = records.map(r => {
    const y = years(r), date = r.date && y && r.date !== String(y[0]) ? `<small>${esc(r.date)}</small>` : "";
    const note = r.note ? `<small>${esc(r.note)}</small>` : "";
    return `<tr><td>${y ? esc(when(y)) : "No date"}${date}</td><td>${esc(r.place)}${note}</td>` +
      `<td><span class="culture"><span class="dot ${tone(r.culture)}"></span>${esc(r.culture)}</span></td></tr>`;
  });
  return `<table class="records"><thead><tr><th>When</th><th>Where</th><th>Culture</th></tr></thead>` +
    `<tbody>${rows.join("")}</tbody></table>`;
}
