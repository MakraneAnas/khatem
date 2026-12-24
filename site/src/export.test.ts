import { expect, test } from "vitest";
import { exportSvg } from "./export";
import { unit } from "./fixtures";

test("the size in millimetres, the name, the page and the licence", () => {
  const s = exportSvg(unit, { widthMm: 300, heightMm: 200, cellMm: 50 });
  for (const part of ['width="300mm"', 'height="200mm"', 'viewBox="0 0 300 200"', "data5/J09A",
                      "https://tilingsearch.mit.edu/HTML/data5/J09A.html", "CC BY-NC-SA 2.0"]) expect(s).toContain(part);
  expect(s.match(/<polygon/g)).toHaveLength(24);              // 6 by 4 cells of 50 mm
});
test("too many tiles is refused, with the count", () => {
  expect(() => exportSvg(unit, { widthMm: 3000, heightMm: 3000, cellMm: 5 })).toThrow(/360000 tiles/);
});
test("a drawing that doesn't repeat is fitted, not repeated", () => {
  expect(exportSvg({ ...unit, kind: "drawn", cell: [] }, { widthMm: 300, heightMm: 200, cellMm: 50 }).match(/<polygon/g)).toHaveLength(1);
});
test("the file has the colours you chose", () => {
  const s = exportSvg({ ...unit, groups: ["#123456"], ground: "#ff0000" }, { widthMm: 100, heightMm: 100, cellMm: 50 });
  expect(s).toContain('fill="#123456"'); expect(s).toContain('fill="#ff0000"');
});
