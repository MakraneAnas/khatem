import { expect, test } from "vitest";
import { bounds, type Point } from "./draw";
import { star, unit } from "./fixtures";
import { levels, pieces, thin } from "./pieces";
import { area } from "./shapes";

const size = { widthMm: 300, heightMm: 200, cellMm: 70 };
const square = (x: number, side: number): Point[] => [[x, x], [x + side, x], [x + side, x + side], [x, x + side]];

test("the pieces fill the rectangle, and stay in it", () => {
  const all = pieces(star, size);
  expect(all.reduce((s, q) => s + area(q.pts), 0)).toBeCloseTo(60000, 3);
  const [x0, y0, x1, y1] = bounds(all);
  expect([x0, y0]).toEqual([0, 0]); expect(x1).toBeCloseTo(300); expect(y1).toBeCloseTo(200);
});
test("a whole piece says which tile it copies, and how far from it", () => {
  const whole = pieces(star, size).filter(q => q.whole);
  expect(whole.length).toBeGreaterThan(10);
  for (const { pts, of, at } of whole) star.tiles[of].pts.forEach(([x, y], i) => {
    expect(pts[i][0]).toBeCloseTo(x * 70 + at[0]); expect(pts[i][1]).toBeCloseTo(y * 70 + at[1]);
  });
});
test("a drawing that doesn't repeat is fitted, once", () => {
  const all = pieces({ ...unit, kind: "drawn", cell: [] }, size);
  expect(all).toHaveLength(1); expect(all[0].whole).toBe(true);
  expect(bounds(all)).toEqual([50, 0, 250, 200]);
});
test("a hair of a tile at the frame's edge isn't a piece", () => {
  expect(pieces(unit, { widthMm: 300.005, heightMm: 200, cellMm: 50 })).toHaveLength(24);
  expect(pieces(unit, { widthMm: 301, heightMm: 200, cellMm: 50 })).toHaveLength(28);
});
test("a tile painted on others lies on them", () => {
  const over = { ...unit, groups: ["#111111", "#222222", "#333333"], tiles: [square(0, 1), square(.2, .6), square(.4, .2)].map((pts, g) => ({ g, pts })) };
  expect(levels(over)).toEqual([0, 1, 2]);
  expect(levels({ ...over, kind: "drawn", cell: [] })).toEqual([0, 1, 2]);
  expect(levels({ ...over, tiles: [over.tiles[0], { g: 1, pts: square(.8, .5) }] })).toEqual([0, 1]);   // it lies on a copy too
  expect(levels(star)).toEqual([0, 0]);
});
test("how much of a pattern is thinner than the joint", () => {
  const strips = { ...unit, tiles: [0, .99].map(y => ({ g: 0, pts: [[0, y], [1, y], [1, y ? 1 : .99], [0, y ? 1 : .99]] as Point[] })) };
  expect([thin(strips, { ...size, cellMm: 50 }, 1), thin(strips, { ...size, cellMm: 500 }, 1), thin(unit, size, 0)]).toEqual([.5, 0, 0]);
});
