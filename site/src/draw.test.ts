import { expect, test } from "vitest";
import { placed } from "./draw";
import { unit } from "./fixtures";

test("a unit cell fills a 3 by 2 box with 6 tiles", () => { expect(placed(unit, { w: 3, h: 2 }, 1)).toHaveLength(6); });
test("a drawing that doesn't repeat is placed once", () => {
  expect(placed({ ...unit, kind: "drawn", cell: [] }, { w: 3, h: 2 }, 1)).toHaveLength(1);
});
