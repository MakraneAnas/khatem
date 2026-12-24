import { expect, test } from "vitest";
import type { Point } from "./draw";
import { star } from "./fixtures";
import { area, bevelled, clip, inset, lines, triangles } from "./shapes";

const [STAR, CROSS] = star.tiles.map(t => t.pts.map(([x, y]): Point => [x * 100, y * 100]));
const U: Point[] = [[0, 0], [6, 0], [6, 5], [4, 5], [4, 2], [2, 2], [2, 5], [0, 5]];
const rect = (x: number, y: number, w: number, h: number): Point[] => [[x, y], [x + w, y], [x + w, y + h], [x, y + h]];
const total = (parts: Point[][]): number => parts.reduce((s, p) => s + area(p), 0);
const length = (parts: Point[][]): number => parts.reduce((s, p) => s + p.slice(1).reduce((n, q, i) => n + Math.hypot(q[0] - p[i][0], q[1] - p[i][1]), 0), 0);
/** How far a point is from the closest edge of a polygon. */
const away = ([x, y]: Point, p: Point[]): number => Math.min(...p.map(([ax, ay], i) => {
  const [bx, by] = p[(i + 1) % p.length], l = (bx - ax) ** 2 + (by - ay) ** 2;
  const t = Math.min(1, Math.max(0, ((x - ax) * (bx - ax) + (y - ay) * (by - ay)) / l));
  return Math.hypot(x - ax - t * (bx - ax), y - ay - t * (by - ay));
}));

test("the star and the cross fill their cell", () => { expect(total([STAR, CROSS])).toBeCloseTo(10000, 6); });

test("a tile is cut at the frame, and one that only touches it gives nothing", () => {
  expect(clip(rect(-1, 0, 2, 1), { w: 5, h: 5 }).map(area)).toEqual([1]);
  expect(clip(rect(1, 1, 2, 2), { w: 5, h: 5 })).toEqual([rect(1, 1, 2, 2)]);
  expect(clip(rect(-2, 0, 2, 1), { w: 5, h: 5 })).toEqual([]);
  expect(clip([[5, 2], [7, 1], [7, 3]], { w: 5, h: 5 })).toEqual([]);   // by a corner
});
test("a U cut across its legs gives two parts, with no line between them", () => {
  const legs = clip(U.map(([x, y]): Point => [x, y - 3]), { w: 9, h: 9 });
  expect(legs.map(area)).toEqual([4, 4]);
  expect(legs.map(p => p.length)).toEqual([4, 4]);
  expect(total(clip(U, { w: 9, h: 3 }))).toBeCloseTo(16);
});
test("what the frame cuts off a star is what's missing, whichever way the cut falls", () => {
  for (const cut of [1, 14.6447, 25, 50, 61.3, 85.3553, 99]) {
    const left = clip(STAR, { w: cut, h: 200 }), right = clip(STAR.map(([x, y]): Point => [x - cut, y]), { w: 200, h: 200 });
    expect(total(left) + total(right)).toBeCloseTo(area(STAR), 6);
  }
});

test("every side moves in by the same", () => {
  const [p, ...more] = inset(rect(0, 0, 10, 10), 1);
  expect(more).toEqual([]);
  expect(area(p)).toBeCloseTo(64); expect(p).toHaveLength(4);
  expect(inset(U, 0)).toEqual([U]);
});
test("a thin tile vanishes, and a narrow neck breaks", () => {
  expect(inset(rect(0, 0, 10, 1), .6)).toEqual([]);
  const dumbbell: Point[] = [[0, 0], [4, 0], [4, 1.5], [6, 1.5], [6, 0], [10, 0], [10, 4], [6, 4], [6, 2.5], [4, 2.5], [4, 4], [0, 4]];
  const parts = inset(dumbbell, .6);
  expect(parts).toHaveLength(2);
  for (const p of parts) expect(area(p)).toBeCloseTo(2.8 * 2.8, 6);
});
test("a side that shrinks to nothing just as the shrinking ends leaves one corner, not two", () => {   // from data195/N15
  const tile: Point[] = [[-80.57, 82.72], [-82.85, 85], [-86.06, 85], [-86.06, 81.78], [-83.29, 79.01], [-83.29, 82.22], [-81.07, 82.22]];
  const [p] = inset(tile, .5);
  p.forEach(([x, y], i) => { const [u, v] = p[(i + 1) % p.length]; expect(Math.hypot(u - x, v - y)).toBeGreaterThan(1e-6); });
  for (const v of bevelled(p, .5).flat()) expect(v).toBeLessThan(100);   // and not NaN
});
test("a shrunk star keeps its distance from the star", () => {
  for (const tile of [STAR, CROSS, U]) for (const d of [.1, .5, .9, 2, 5]) {
    for (const p of inset(tile, d)) for (const q of p) expect(away(q, tile)).toBeGreaterThan(d - 1e-6);
  }
  expect(total(inset(STAR, 5))).toBeGreaterThan(area(STAR) * .5);
  expect(inset(STAR, 40)).toEqual([]);
});
test("a bevel keeps its points, even when it doesn't fit", () => {
  for (const d of [1, 30]) {
    const p = bevelled(STAR, d);
    expect(p).toHaveLength(STAR.length);
    expect(area(p)).toBeGreaterThan(0); expect(area(p)).toBeLessThan(area(STAR));
  }
  expect(bevelled(rect(0, 0, 10, 10), 1)).toEqual([[1, 1], [9, 1], [9, 9], [1, 9]]);
});

test("triangles cover a tile, and nothing more", () => {
  for (const tile of [STAR, CROSS, U, rect(0, 0, 3, 2)]) {
    const t = triangles(tile), each = Array.from({ length: t.length / 3 }, (_, i) => area(t.slice(3 * i, 3 * i + 3).map(k => tile[k])));
    expect(each).toHaveLength(tile.length - 2);
    expect(Math.min(...each)).toBeGreaterThan(0);
    expect(each.reduce((a, b) => a + b, 0)).toBeCloseTo(area(tile), 6);
  }
});

test("a line that two tiles share is drawn once", () => {
  expect(length(lines([rect(0, 0, 10, 10), rect(10, 0, 10, 10)]))).toBeCloseTo(70);
  expect(length(lines([rect(0, 0, 20, 10), rect(0, 10, 10, 10), rect(10, 10, 10, 10)]))).toBeCloseTo(110);   // a brick over two squares
  expect(length(lines([rect(0, 0, 10, 10), rect(10.004, 0, 10, 10)]))).toBeCloseTo(70, 1);                  // they meet to within a hair
});
test("on a big wall the drawing's rounding is bigger, and the lines still meet", () => {
  const wall = [rect(0, 0, 1000, 1000), rect(1000.2, .1, 1000, 1000)];
  expect(length(lines(wall))).toBeGreaterThan(7900);
  expect(length(lines(wall, .3))).toBeCloseTo(7000, -1);
});
