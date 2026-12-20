import { expect, test } from "vitest";
import { KEEP, boxes, cut, made, view, type Recipe, type Square } from "./crops";
import { order, problem, shape, type Corner, type Pixels } from "./frame";
import fx from "./phone.fixture.json";
import { agrees, best, vote } from "./vote";

const photo = made(900, 700), corners = fx.corners as Corner[];
/** The largest gap, in grey levels, between a picture and Python's samples [x, y, r, g, b]. */
const gap = (p: Pixels, at: number[][]) =>
  Math.max(...at.flatMap(([x, y, ...rgb]) => rgb.map((v, c) => Math.abs(v - p.data[(y * p.width + x) * 4 + c]))));

test("corners are ordered and measured as in Python", () => {
  expect(order(fx.shuffled as Corner[])).toEqual(fx.corners);
  for (const { w, h, shape: want } of fx.shapes) expect(shape(corners, w, h)).toEqual(want);
});
test("a frame and a whole photo look as they do to Python", () => {
  for (const want of fx.views) {
    const p = view(photo, want.corners as Corner[] | null, want.longest);
    expect([p.width, p.height]).toEqual([want.width, want.height]);
    expect(gap(p, want.at)).toBeLessThanOrEqual(1);
  }
});
test("a photo is kept as large as Python keeps it", () => {   // it is opened before model.json has come
  expect(KEEP).toBe(fx.recipe.keep);
});
test("the squares are Python's, to the pixel", () => {
  for (const { w, h, boxes: want } of fx.boxes) expect(boxes(w, h, fx.recipe as Recipe)).toEqual(want);
});
test("a crop is resized as OpenCV does it, up and down", () => {
  for (const { box, at } of fx.cuts) {
    const out = new Float32Array(3 * 160 * 160); cut(photo, [box as Square], 160, out);
    for (const [x, y, ...rgb] of at) rgb.forEach((v, c) => expect(Math.abs(out[c * 25600 + y * 160 + x] * 255 - v)).toBeLessThan(1.01));
  }
});
test("the vote is Python's, and shares add up to 1", () => {
  const score = vote(new Float32Array(fx.vote.logits.flat()), 5, 3), all = best(score, [..."abcdefgh"], 8);
  fx.vote.score.forEach((v, i) => expect(score[i]).toBeCloseTo(v, 6));
  expect(all.reduce((s, m) => s + m.share, 0)).toBeCloseTo(1);
  expect(all[0].share).toBeGreaterThanOrEqual(all[1].share);
});
test("a bad frame is explained", () => {
  expect(problem([[.1, .1], [.9, .1], [.9, .9], [.1, .9]], 1000, 1000)).toBeNull();
  expect(problem([[.1, .1], [.2, .1], [.2, .2], [.1, .2]], 1000, 1000)).toContain("100 pixels");
  expect(problem([[.1, .1], [.9, .1], [.4, .5], [.1, .9]], 1000, 1000)).toContain("inside");
  expect(problem([[0, .4], [1, .4], [1, .44], [0, .44]], 4096, 4096)).toContain("shorter stretch");
});
test("a graphics chip that answers wrongly is caught", () => {
  const want = { best: [1, 0], logit: [5, 7] }, says = (...v: number[]) => agrees(new Float32Array(v), want);
  expect(says(0, 5.1, 1, 7, 2, 0)).toBe(true);
  expect(says(0, 5, 1, 7, 2, 9)).toBe(false);      // another pattern wins
  expect(says(0, 6, 1, 7, 2, 0)).toBe(false);      // the right one, but far too sure
  expect(says(0, NaN, 1, 7, 2, 0)).toBe(false);
});
