import { expect, test } from "vitest";
import { view } from "./draw";
import { unit } from "./fixtures";
import { percent } from "./html";
import { truth, verdict } from "./matches";
import type { Answer } from "./recognise";
import type { Sample } from "./shot";

const matches = Array.from({ length: 20 }, (_, i) => ({ id: `a/${i + 1}`, share: .05 }));
const sample = (...patterns: string[]) => ({ patterns }) as Sample;

test("sure and not sure read differently", () => {
  expect(verdict({ sure: true } as Answer).title).toBe("The closest patterns");
  expect(verdict({ sure: false } as Answer)).toEqual({ title: "Not sure",
    text: "No drawing stands out, so this pattern may not be in the library. These are the closest, in case one is right." });
});
test("shares in words", () => {
  expect([.824, .05, .004, 0].map(percent)).toEqual(["82%", "5%", "under 1%", "under 1%"]);
});
test("a sample tells the truth", () => {
  expect(truth(sample("a/1"), matches, 5)).toBe("The right pattern is the first one.");
  expect(truth(sample("b/9", "a/3"), matches, 5)).toBe("Khatem's first answer is wrong here. The right pattern is number 3.");
  expect(truth(sample("a/15"), matches, 5)).toBe("Khatem gets this one wrong. The right pattern is number 15.");
  expect(truth(sample("b/9"), matches, 5)).toBe("Khatem gets this one wrong. The right pattern isn't in its first twenty.");
  expect(truth(sample(), matches, 5)).toBe("This pattern isn't in the library, so \"Not sure\" is the right answer.");
});
test("a card shows a few repeats", () => {
  const v = view(unit, { w: 600, h: 600, across: 2.5, tiles: 4000 });
  expect(v.box).toEqual({ w: 600, h: 600 }); expect(v.cell).toBeCloseTo(240);
  const drawn = view({ ...unit, kind: "drawn", cell: [] }, { w: 600, h: 600, across: 2.5, tiles: 4000 });
  expect(drawn.box).toEqual({ w: 600, h: 600 }); expect(drawn.cell).toBeCloseTo(580);   // once, with a margin
  expect(view(unit).box).toEqual({ w: 1200, h: 600 }); expect(view(unit).cell).toBeCloseTo(1200 / 3.5);   // the pattern page's own
});
