/** A pattern as the pieces someone will cut or place: each tile in the rectangle, cut at its edge, in millimetres. */
import { bounds, copies, placed, repeats, type Pattern, type Point } from "./draw";
import { scaleOf, type Size } from "./export";
import { area, clip, inset, triangles } from "./shapes";

/** `of` is the tile it copies and `at` how far from it, so whole copies of a tile can share a shape. */
export type Piece = { g: number, pts: Point[], of: number, at: Point, whole: boolean };

/** How far off a tile's edge may be at this size: the library rounds to 4 decimals. */
export const hair = (scale: number): number => Math.max(.02, 3e-4 * scale);

export function pieces(p: Pattern, o: Size): Piece[] {
  const box = { w: o.widthMm, h: o.heightMm }, scale = scaleOf(p, o), out: Piece[] = [];
  if (!repeats(p)) return placed(p, box, scale).map((t, of) => ({ ...t, of, at: [0, 0], whole: true }));
  const index = new Map(p.tiles.map((t, i) => [t, i]));
  copies(p, box, scale, (t, dx, dy) => {
    const pts = t.pts.map(([x, y]): Point => [x * scale + dx, y * scale + dy]), of = index.get(t)!, at: Point = [dx, dy];
    const [x0, y0, x1, y1] = bounds([{ g: t.g, pts }]);
    if (x0 >= 0 && y0 >= 0 && x1 <= box.w && y1 <= box.h) return out.push({ g: t.g, pts, of, at, whole: true });
    for (const part of clip(pts, box)) if (inset(part, hair(scale) / 2).length) out.push({ g: t.g, pts: part, of, at, whole: false });
  });
  return out;
}

/** The share of the tiles that are thinner than a joint this wide, so that nothing of them would be left. */
export function thin(p: Pattern, o: Size, jointMm: number): number {
  const scale = scaleOf(p, o);
  return p.tiles.filter(t => !inset(t.pts.map(([x, y]): Point => [x * scale, y * scale]), jointMm / 2).length).length / p.tiles.length;
}

const holds = (p: Point[], [x, y]: Point): boolean => p.reduce((inside, [ax, ay], i) => {
  const [bx, by] = p[(i + 1) % p.length];
  return (ay > y) !== (by > y) && x < (bx - ax) * (y - ay) / (by - ay) + ax ? !inside : inside;
}, false);

/** How many tiles each tile lies on. Nearly every drawing has its tiles side by side, but a dozen paint some over others. */
export function levels(p: Pattern): number[] {
  const out = p.tiles.map(() => 0), shifts: Point[] = [[0, 0]];
  if (repeats(p)) {
    const [a, b] = p.cell;
    if (p.tiles.reduce((s, t) => s + area(t.pts), 0) < 1.002 * Math.abs(a[0] * b[1] - a[1] * b[0])) return out;   // no room for any
    shifts.length = 0;
    for (let i = -2; i <= 2; i++) for (let j = -2; j <= 2; j++) shifts.push([i * a[0] + j * b[0], i * a[1] + j * b[1]]);
  }
  // The tiles seen so far, by the squares of a grid that they lie in: only those can lie under the next one
  const boxes = p.tiles.map(t => bounds([t])), side = boxes.reduce((s, [x0, y0, x1, y1]) => s + Math.max(x1 - x0, y1 - y0), 0) / boxes.length;
  const seen = new Map<string, number[]>(), square = (v: number): number => Math.floor(v / side);
  p.tiles.forEach(({ pts }, i) => {
    const t = triangles(pts), corners = Array.from({ length: t.length / 3 }, (_, k) => t.slice(3 * k, 3 * k + 3).map(c => pts[c]));
    const [a, b, c] = corners.reduce((x, y) => area(y) > area(x) ? y : x), x = (a[0] + b[0] + c[0]) / 3, y = (a[1] + b[1] + c[1]) / 3;   // a point well inside it
    for (const [dx, dy] of shifts) for (const j of seen.get(`${square(x - dx)},${square(y - dy)}`) ?? []) {
      if (out[j] >= out[i] && holds(p.tiles[j].pts, [x - dx, y - dy])) out[i] = out[j] + 1;
    }
    const [x0, y0, x1, y1] = boxes[i];
    for (let u = square(x0); u <= square(x1); u++) for (let v = square(y0); v <= square(y1); v++) {
      const key = `${u},${v}`, some = seen.get(key);
      if (some) some.push(i); else seen.set(key, [i]);
    }
  });
  return out;
}
