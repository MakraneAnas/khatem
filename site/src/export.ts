/** The pattern as an SVG file to keep: its size in millimetres, with its name, page, credit and licence inside. */
import { bounds, copies, svg, type Box, type Pattern } from "./draw";
import { LICENCE, esc, fileName } from "./html";

export const MAX_TILES = 60000;

export type Size = { widthMm: number, heightMm: number, cellMm: number };

const repeats = (p: Pattern): boolean => p.kind === "repeats" && p.cell.length === 2;

/** "border" and "drawn": the longest side that fits the drawing into the rectangle. */
function fitted(p: Pattern, box: Box): number {
  const [x0, y0, x1, y1] = bounds(p.tiles), dw = Math.max(x1 - x0, 1e-9), dh = Math.max(y1 - y0, 1e-9);
  return Math.min(box.w / dw, box.h / dh) * Math.max(dw, dh);
}

/**
 * How many tiles the file would hold: exact, counted without building a polygon, or "about" when it is far over
 * the limit, where counting exactly would take long.
 */
export function tileCount(p: Pattern, o: Size): { n: number, about: boolean } {
  for (const v of [o.widthMm, o.heightMm, o.cellMm]) {
    if (!(v > 0) || !Number.isFinite(v)) throw new Error("The width, the height and the repeat size must be more than 0.");
  }
  if (!repeats(p)) return { n: p.tiles.length, about: false };
  const [a, b] = p.cell, area = Math.abs(a[0] * b[1] - a[1] * b[0]) * o.cellMm ** 2 || 1;
  const guess = p.tiles.length * o.widthMm * o.heightMm / area;
  if (guess > 10 * MAX_TILES) return { n: Math.round(guess / 1000) * 1000, about: true };
  return { n: copies(p, { w: o.widthMm, h: o.heightMm }, o.cellMm), about: false };
}

/**
 * The coloured tiles covering a rectangle of widthMm by heightMm, clipped to it, |a| = cellMm; "border" and "drawn"
 * are fitted into the rectangle instead. Over MAX_TILES it throws, with the count, before building anything.
 */
export function exportSvg(p: Pattern, o: Size): string {
  const { n, about } = tileCount(p, o);
  if (n > MAX_TILES) {
    throw new Error(`This would hold ${about ? "about " : ""}${n} tiles: make the tiles bigger or the rectangle smaller.`);
  }
  const box = { w: o.widthMm, h: o.heightMm };
  const head = `<title>${esc(`${p.title} (${p.id})`)}</title>` +
    `<desc>${esc(`${p.page} Drawing: ${p.credit}, ${LICENCE}. No commercial use. Share alike.`)}</desc>`;
  return `<?xml version="1.0" encoding="UTF-8"?>\n` + svg(p, box, repeats(p) ? o.cellMm : fitted(p, box), { unit: "mm", head }) + "\n";
}

/** "data5/J09A" -> "khatem-data5__J09A.svg". */
export const exportName = (id: string): string => `khatem-${fileName(id)}.svg`;

/** Save the text as a file, in the browser: nothing leaves it. */
export function download(name: string, text: string): void {
  const url = URL.createObjectURL(new Blob([text], { type: "image/svg+xml" }));
  const a = Object.assign(document.createElement("a"), { href: url, download: name });
  document.body.append(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 10000);
}
