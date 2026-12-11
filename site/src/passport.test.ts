import { expect, test } from "vitest";
import { mapSvg, project, timelineSvg } from "./passport";

const rec = (place: string, at: [number, number] | null, years: [number, number] | null = null) =>
  ({ place, note: "", region: "", culture: "Islamic", years, date: "", at });

test("the atlas's projection", () => {
  const [x, y] = project([34.03, -5.0]);
  expect(x).toBeCloseTo(-50 * Math.cos(36 * Math.PI / 180), 6); expect(y).toBeCloseTo(-340.3, 6);
});
test("one mark per place", () => {
  const svg = mapSvg([rec("Fez", [34.03, -5]), rec("Fez", [34.03, -5]), rec("Cairo", [30.04, 31.24]), rec("Egypt", null)], []);
  expect(svg.match(/<circle/g)).toHaveLength(2);
});
test("thin records say so", () => {
  expect(mapSvg([rec("Egypt", null)], [])).toContain("No record has a place on the map");
  expect(timelineSvg([rec("Egypt", null)])).toContain("No dated record");
});
