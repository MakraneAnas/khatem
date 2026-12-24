/** A pattern file, and its tiles placed in a box: repeated if the pattern repeats, once if it is shown as drawn. */
import type { Kind } from "./data";

export type Point = [number, number];
export type Tile = { g: number, pts: Point[] };
export type Rec = {
  place: string, note: string, region: string, culture: string,
  years: [number, number] | null, date: string, at: [number, number] | null,
};
/** The library file: y points down, as in SVG. For "repeats", `cell` is [a, b] with |a| = 1 and the tiles are the
 * cell's; otherwise `cell` is [] and the tiles are the whole drawing, its longest side 1. */
export type Pattern = {
  id: string, title: string, page: string, symmetry: string, stars: number[], regions: string[], kind: Kind,
  cell: Point[], groups: string[], tiles: Tile[], records: Rec[], credit: string,
  ground?: string,   // the background's colour, once someone chose one: the library's files have none
};
export type Box = { w: number, h: number };

/** [x0, y0, x1, y1] around every point of the tiles. */
export function bounds(tiles: Tile[]): [number, number, number, number] {
  let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
  for (const t of tiles) for (const [x, y] of t.pts) {
    if (x < x0) x0 = x; if (x > x1) x1 = x; if (y < y0) y0 = y; if (y > y1) y1 = y;
  }
  return x0 <= x1 ? [x0, y0, x1, y1] : [0, 0, 0, 0];
}

export const repeats = (p: Pattern): boolean => p.kind === "repeats" && p.cell.length === 2;

/** The open range of whole numbers i with lo < c + i·k < hi, as [first, last]; k = 0 keeps all or none. */
function range(c: number, k: number, lo: number, hi: number): [number, number] {
  if (Math.abs(k) < 1e-12) return lo < c && c < hi ? [-Infinity, Infinity] : [1, 0];
  const a = (lo - c) / k, b = (hi - c) / k;
  return [Math.floor(Math.min(a, b)) + 1, Math.ceil(Math.max(a, b)) - 1];
}

/**
 * Visit every copy of every tile that overlaps the box (sharing an edge isn't overlapping), tile by tile in paint
 * order, so a large tile painted first stays under the small ones of every copy. Returns how many there are,
 * which costs no polygon: the export counts before it builds.
 */
export function copies(p: Pattern, box: Box, cell: number, visit?: (t: Tile, dx: number, dy: number) => void): number {
  if (!repeats(p)) { visit?.(p.tiles[0], 0, 0); return p.tiles.length ? 1 : 0; }
  const [[ax, ay], [bx, by]] = p.cell.map(([x, y]) => [x * cell, y * cell]);
  const det = ax * by - ay * bx;
  let n = 0;
  for (const t of p.tiles) {
    const [x0, y0, x1, y1] = bounds([t]).map(v => v * cell);
    // the copy moved by d overlaps the box when d lies in this open rectangle
    const lx = -x1, hx = box.w - x0, ly = -y1, hy = box.h - y0;
    const ts = [[lx, ly], [hx, ly], [lx, hy], [hx, hy]].map(([x, y]) => (ax * y - ay * x) / det);
    for (let j = Math.floor(Math.min(...ts)); j <= Math.ceil(Math.max(...ts)); j++) {
      const [i0, i1] = range(j * bx, ax, lx, hx), [k0, k1] = range(j * by, ay, ly, hy);
      const first = Math.max(i0, k0), last = Math.min(i1, k1);
      if (last < first) continue;
      n += last - first + 1;
      if (visit) for (let i = first; i <= last; i++) visit(t, i * ax + j * bx, i * ay + j * by);
    }
  }
  return n;
}

/**
 * The tiles to paint in a box of w by h, in paint order. "repeats": every copy that overlaps the box, |a| scaled to
 * `cell`, the cell's corner at the box's corner. "border" and "drawn": the drawing once, its longest side `cell`,
 * centred in the box.
 */
export function placed(p: Pattern, box: Box, cell: number): Tile[] {
  if (!repeats(p)) {
    const [x0, y0, x1, y1] = bounds(p.tiles);
    const s = cell / Math.max(x1 - x0, y1 - y0, 1e-12);
    const ox = (box.w - (x1 - x0) * s) / 2 - x0 * s, oy = (box.h - (y1 - y0) * s) / 2 - y0 * s;
    return p.tiles.map(t => ({ g: t.g, pts: t.pts.map(([x, y]) => [x * s + ox, y * s + oy] as Point) }));
  }
  const out: Tile[] = [];
  copies(p, box, cell, (t, dx, dy) => out.push({ g: t.g, pts: t.pts.map(([x, y]) => [x * cell + dx, y * cell + dy] as Point) }));
  return out;
}

/** At most about this many tiles in the page's frame, so a cell of thousands of tiles still draws quickly. */
const VIEW_TILES = 20000;

/** The frame and the cell size: a few repeats across for a pattern that repeats; a drawing fitted with a margin. The
 * page's own frame, or one of `w` by `h` with that many repeats across and at most about that many tiles. */
export function view(p: Pattern, o?: { w: number, h: number, across: number, tiles: number }): { box: Box, cell: number } {
  const { w, across, tiles } = o ?? { w: 1200, across: 3.5, tiles: VIEW_TILES }, margin = w / 30;
  if (repeats(p)) {
    const [a, b] = p.cell, area = Math.abs(a[0] * b[1] - a[1] * b[0]) || 1, h = o?.h ?? 600;
    const cell = Math.max(w / (across * Math.max(1, Math.hypot(b[0], b[1]))), Math.sqrt(p.tiles.length * w * h / (tiles * area)));
    return { box: { w, h }, cell };
  }
  const [x0, y0, x1, y1] = bounds(p.tiles), dw = Math.max(x1 - x0, 1e-9), dh = Math.max(y1 - y0, 1e-9);
  const h = o?.h ?? Math.round(Math.min(1000, Math.max(360, w * dh / dw)));
  return { box: { w, h }, cell: Math.min((w - margin) / dw, (h - margin) / dh) * Math.max(dw, dh) };
}

const num = (v: number): string => String(Math.round(v * 100) / 100);

/** Black lines on a light one-colour drawing, white on a dark one, as the thumbnails have them. */
function lineColour(hex: string): string {
  const v = [1, 3, 5].map(i => parseInt(hex.slice(i, i + 2), 16) / 255);
  return (v[0] + v[1] + v[2]) / 3 > 0.5 ? "#000000" : "#ffffff";
}

/** A group's fill, and its lines: thin and of the same colour, so that no gap shows between two tiles, or black or white
 * in a drawing of one colour, which would otherwise be one blot. */
function inks(p: Pattern, g: number): [string, string] {
  const fill = p.groups[g] ?? "#888888";
  return [fill, p.groups.length === 1 ? lineColour(fill) : fill];
}

/** Gives a drawing already on the page the pattern's colours. */
export function paint(drawing: Element, p: Pattern): void {
  for (const e of drawing.querySelectorAll("[data-g]")) {
    const g = e.getAttribute("data-g")!;
    if (g === "ground") { if (p.ground) e.setAttribute("fill", p.ground); continue; }
    const [fill, stroke] = inks(p, Number(g));
    e.setAttribute("fill", fill); e.setAttribute("stroke", stroke);
  }
}

let clips = 0;

/**
 * The <svg> of the tiles in the box, clipped to it. `unit` is appended to width and height ("mm" for an export),
 * `head` goes first inside (an export's title and description). Tiles of one colour in a row share a <g>, which says
 * which of the pattern's colours it is.
 */
export function svg(p: Pattern, box: Box, cell: number, o: { unit?: string, head?: string } = {}): string {
  const width = cell / (repeats(p) ? 250 : 900) * (p.groups.length === 1 ? 1 : 0.4), w = num(box.w), h = num(box.h);
  const parts: string[] = p.ground ? [`<rect data-g="ground" width="${w}" height="${h}" fill="${p.ground}"/>`] : [];
  let run = -1;
  for (const t of placed(p, box, cell)) {
    if (t.g !== run) {
      if (run >= 0) parts.push("</g>");
      run = t.g;
      const [fill, stroke] = inks(p, t.g);
      parts.push(`<g data-g="${t.g}" fill="${fill}" stroke="${stroke}">`);
    }
    parts.push(`<polygon points="${t.pts.map(([x, y]) => num(x) + "," + num(y)).join(" ")}"/>`);
  }
  if (run >= 0) parts.push("</g>");
  const id = `frame${++clips}`, u = o.unit ?? "";
  return `<svg xmlns="http://www.w3.org/2000/svg" width="${w}${u}" height="${h}${u}" viewBox="0 0 ${w} ${h}">` +
    (o.head ?? "") + `<defs><clipPath id="${id}"><rect width="${w}" height="${h}"/></clipPath></defs>` +
    `<g clip-path="url(#${id})" stroke-width="${num(Math.max(width, 0.01))}" stroke-linejoin="round">${parts.join("")}</g></svg>`;
}
