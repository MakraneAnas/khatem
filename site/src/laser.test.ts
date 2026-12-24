import { expect, test } from "vitest";
import { star, unit } from "./fixtures";
import { laserSvg } from "./laser";

const cut = { widthMm: 300, heightMm: 200, cellMm: 50, jointMm: 1, kerfMm: .2, engrave: false };
const paths = (svg: string): string[] => [...svg.matchAll(/<path d="([^"]*)"/g)].map(m => m[1]);
const points = (d: string): number[][] => [...d.matchAll(/([\d.-]+) ([\d.-]+)/g)].map(m => [Number(m[1]), Number(m[2])]);
const layer = (svg: string, name: string): string => svg.match(new RegExp(`<g[^>]*inkscape:label="${name}[^>]*>(.*?)</g>`, "s"))![1];

test("a closed path for each piece, and nothing filled or hidden", () => {
  const { text, cut: n, lost } = laserSvg(unit, cut);
  expect(paths(text)).toHaveLength(24); expect([n, lost]).toEqual([24, 0]);
  for (const d of paths(text)) expect(d).toMatch(/^M[^MZ]+Z$/);
  expect(text).toContain('fill="none"'); expect(text).not.toMatch(/clip|<rect|<polygon/);
});
test("the joint is taken from each side, and the kerf given back", () => {
  const xs = points(paths(laserSvg(unit, cut).text)[0]).map(p => p[0]);
  expect(Math.max(...xs) - Math.min(...xs)).toBeCloseTo(49.2);   // 50, less a joint of 1, plus a kerf of .2
});
test("a joint thinner than the kerf is refused, and sizes that make no sense", () => {
  expect(() => laserSvg(unit, { ...cut, jointMm: .1 })).toThrow("The joint can't be thinner than the kerf");
  expect(() => laserSvg(unit, { ...cut, kerfMm: -1 })).toThrow("0 or more");
  expect(() => laserSvg(unit, { ...cut, cellMm: 0 })).toThrow("more than 0");
  expect(() => laserSvg(unit, { ...cut, widthMm: 30000, cellMm: 5 })).toThrow(/tiles: make the tiles bigger/);
});
test("a layer for each colour, each in a line colour of its own", () => {
  const { text } = laserSvg(star, cut);
  expect(paths(layer(text, "Cut: colour 1, #16307c")).length).toBeGreaterThan(20);
  expect(paths(layer(text, "Cut: colour 2, #f4f1e6")).length).toBeGreaterThan(20);
  const strokes = [...text.matchAll(/stroke="([^"]+)"/g)].map(m => m[1]);
  expect(new Set(strokes).size).toBe(strokes.length);
});
test("pieces thinner than the joint are left out, and counted", () => {
  const thin = { ...unit, tiles: [{ g: 0, pts: [[0, 0], [1, 0], [1, .99], [0, .99]] }, { g: 0, pts: [[0, .99], [1, .99], [1, 1], [0, 1]] }] } as typeof unit;
  const { text, cut: n, lost } = laserSvg(thin, cut);   // strips of .5 mm between the tiles
  expect([paths(text).length, n, lost]).toEqual([24, 24, 24]);
});
test("the board has its outline, and each joint line once", () => {
  const { text, cut: n } = laserSvg(unit, { ...cut, engrave: true });
  const engraved = paths(layer(text, "Engrave")).map(points);
  const length = engraved.reduce((s, l) => s + l.slice(1).reduce((t, p, i) => t + Math.hypot(p[0] - l[i][0], p[1] - l[i][1]), 0), 0);
  expect(length).toBeCloseTo(5 * 300 + 7 * 200, 3);
  expect(paths(layer(text, "Cut: base board"))).toEqual(["M0 0L300 0L300 200L0 200Z"]);
  expect(n).toBe(24);
});
test("true size, with the name, the page, the credit and the licence", () => {
  const { text } = laserSvg(unit, cut);
  for (const part of ['width="300mm"', 'height="200mm"', 'viewBox="0 0 300 200"', "data5/J09A",
                      "https://tilingsearch.mit.edu/HTML/data5/J09A.html", "CC BY-NC-SA 2.0", "No commercial use"]) expect(text).toContain(part);
});
