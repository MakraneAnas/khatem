import { expect, test } from "vitest";
import { placed, svg } from "./draw";
import { star, unit } from "./fixtures";

test("a unit cell fills a 3 by 2 box with 6 tiles", () => { expect(placed(unit, { w: 3, h: 2 }, 1)).toHaveLength(6); });
test("a drawing that doesn't repeat is placed once", () => {
  expect(placed({ ...unit, kind: "drawn", cell: [] }, { w: 3, h: 2 }, 1)).toHaveLength(1);
});
test("each colour can be found on the page, and the background too", () => {
  const plain = svg(star, { w: 300, h: 200 }, 100), over = svg({ ...star, ground: "#ff0000" }, { w: 300, h: 200 }, 100);
  expect(plain).toMatch(/<g data-g="0" fill="#16307c"/); expect(plain).toMatch(/<g data-g="1" fill="#f4f1e6"/);
  expect(plain).not.toContain("ground");
  expect(over).toMatch(/<rect data-g="ground" width="300" height="200" fill="#ff0000"\/>.*<polygon/);   // under the tiles
});
