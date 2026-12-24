import { readFileSync } from "node:fs";
import { expect, test } from "vitest";
import { nth, page, signed, type Results } from "./how";
import { CODE, esc } from "./html";

const real: Results = JSON.parse(readFileSync(new URL("../public/results/results.json", import.meta.url), "utf-8"));
const html = page(real), text = html.replace(/<[^>]+>/g, " ").replace(/\s+/g, " ");
const times = (part: string): number => html.split(part).length - 1;

test("the page opens with the score, the baseline's, and when it was measured", () => {
  const [khatem, baseline] = real.scores, first = text.slice(0, 700);
  for (const s of [khatem, baseline]) { expect(first).toContain(`${s["5"].hits}`); expect(first).toContain(`${Math.round(s["5"].rate * 100)}%`); }
  expect(first).toContain(`${real.n} `); expect(first).toContain("24 December 2026");
});
test("every wall it missed is shown, with where the right pattern came", () => {
  expect(real.misses).toHaveLength(real.n - real.scores[0]["5"].hits);
  expect(times(`<li class="miss">`)).toBe(real.misses.length);
  for (const m of real.misses) { expect(html).toContain(`results/${m.photo}`); expect(text).toContain(`came ${nth(m.rank)}`); }
});
test("every photo has its author, its licence and a link to its page", () => {
  for (const { credit: c } of [...real.pairs, ...real.misses]) for (const part of [c.author, c.licence_url, c.page]) expect(html).toContain(esc(part));
});
test("an effect that may be worth nothing is said so in words", () => {
  const chance = real.effects.filter(e => e.lo < 0 && e.hi > 0);
  expect(chance.length).toBeGreaterThan(0); expect(times("could be chance")).toBe(chance.length);
  expect(times("<small>clear</small>")).toBe(real.effects.length - chance.length);
});
test("the weak spot is told: walls whose drawing comes from another building", () => {
  const { elsewhere, there } = real.recorded;
  expect(text).toContain(`${there.five} of ${there.n}`); expect(text).toContain(`${elsewhere.five} of the other ${elsewhere.n}`);
});
test("it says when these walls had been scored before", () => {
  const { earlier } = real;
  expect(text).toContain("scored once before, on 15 December 2026"); expect(text).toContain(`the same network found ${earlier["5"]}`);
});
test("nothing is left blank", () => { expect(html).not.toMatch(/undefined|NaN|null|\[object/); });
test("places are counted in words, and changes carry their sign", () => {
  expect([1, 2, 3, 4, 11, 12, 13, 21, 63, 113, 1283].map(nth)).toEqual(["1st", "2nd", "3rd", "4th", "11th", "12th", "13th", "21st", "63rd", "113th", "1,283rd"]);
  expect([-.357, 0, .0071].map(signed)).toEqual(["−0.36", "0.00", "+0.01"]);
});
test("it says what the network knew before, and where the code is", () => {
  expect(text).toContain("ImageNet"); expect(html).toContain(`href="${CODE}"`);
});
