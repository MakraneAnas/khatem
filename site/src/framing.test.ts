import { expect, test } from "vitest";
import { moved, progress } from "./framing";
import { START } from "./shot";

test("a corner stays on the photo, and the others don't move", () => {
  expect(moved(START, 0, -1, -1)).toEqual([[0, 0], ...START.slice(1)]);
  expect(moved(START, 2, 1, 0)[2]).toEqual([1, START[2][1]]);
  expect(START[0]).toEqual([.15, .15]);
});
test("progress in words", () => {
  expect(progress({ stage: "fetch", done: 9.2e6, total: 17.6e6 })).toBe("Getting ready: 9 of 18 MB, the first time only");
  expect(progress({ stage: "look", done: 32, total: 70 })).toBe("Looking: 32 of 70 pieces");
});
