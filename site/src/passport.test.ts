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
test("the timeline is drawn at the width it gets, so its years stay readable on a phone", () => {
  const recs = [rec("Fez", null, [1350, 1350]), rec("Cairo", null, [1100, 1105])];
  for (const width of [256, 310, 700, 1000]) {
    const svg = timelineSvg(recs, width);
    expect(svg).toContain(`viewBox="0 -4 ${width} `);
    const labels = [...svg.matchAll(/<text x="([\d.]+)"/g)].map(m => Number(m[1]));
    expect(labels.length).toBeGreaterThan(2);
    for (let i = 1; i < labels.length; i++) expect(labels[i] - labels[i - 1]).toBeGreaterThanOrEqual(40);   // "1800" is about 30 wide
  }
});
