import { expect, test } from "vitest";
import { intervals, type Row, type Scale } from "./chart";

const scale: Scale = { min: -.6, max: .2, ticks: [-.6, -.2, .2], tick: v => v.toFixed(1), text: v => v.toFixed(2) };
const row = (more: Partial<Row>): Row => ({ name: "Blur", value: -.2, lo: -.4, hi: 0, ...more });
const draw = (...rows: Row[]) => intervals([["", rows]], scale, "What each effect is worth", ["Effect", "Change"]);

test("a value and its interval sit where the scale says", () => {
  const html = draw(row({}));
  expect(html).toContain(`<span class="reach" style="left:25%;right:25%"></span><span class="at" style="left:50%"></span>`);
  for (const left of [0, 50, 100]) expect(html).toContain(`style="left:${left}%"`);   // the ticks
});
test("an interval longer than the scale stops at its edge", () => {
  expect(draw(row({ lo: -2, hi: 1 }))).toContain(`style="left:0%;right:0%"`);
});
test("every number drawn is also written, in a row a screen reader can read", () => {
  const html = draw(row({ note: "clear" }));
  expect(html).toContain(`<th scope="row">Blur <small>clear</small></th>`);
  expect(html).toContain(`<td>-0.20 <small>-0.40 to 0.00</small></td>`);
  expect(html).toMatch(/<td class="plot" aria-hidden="true">/);   // the drawing says nothing more
});
test("groups are named, and any text is safe", () => {
  const html = intervals([["First <five>", [row({ name: "<b>" })]]], scale, "A & B", ["Model", "Share"]);
  expect(html).toContain("First &lt;five&gt;"); expect(html).toContain("&lt;b&gt;"); expect(html).toContain("A &amp; B");
});
