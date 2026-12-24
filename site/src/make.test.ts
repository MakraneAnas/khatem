import { expect, test } from "vitest";
import { star, unit } from "./fixtures";
import { GLAZES, choose, gaps, recoloured } from "./make";

test("the background counts as a colour only where it shows", () => {
  expect([unit, star].map(gaps)).toEqual([false, false]);
  expect(gaps({ ...star, tiles: [star.tiles[0]] })).toBe(true);             // stars alone
  expect(gaps({ ...unit, kind: "drawn", cell: [] })).toBe(true);            // around a panel
});
test("the colours you chose stay for the visit, and the catalogue's come back", () => {
  expect(recoloured(star)).toEqual(star);
  choose(star, 1, "#123456"); choose(star, "ground", "#ff0000");
  expect(recoloured(star).groups).toEqual(["#16307c", "#123456"]);
  expect(recoloured(star).ground).toBe("#ff0000");
  expect(star.groups[1]).toBe("#f4f1e6");                                   // the catalogue's own aren't touched
  expect(recoloured(unit)).toEqual(unit);                                   // nor another pattern's
  choose(star, "all", null);
  expect(recoloured(star)).toEqual(star);
});
test("glazes have a name and a colour", () => {
  for (const [name, colour] of GLAZES) { expect(name).toMatch(/^[A-Z][a-z ]+$/); expect(colour).toMatch(/^#[0-9a-f]{6}$/); }
  expect(new Set(GLAZES.map(g => g[1])).size).toBe(GLAZES.length);
});
