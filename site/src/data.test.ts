import { expect, test } from "vitest";
import { facets, filterIndex, type Entry } from "./data";

const e = (id: string, o: Partial<Entry> = {}): Entry =>
  ({ id, title: id, symmetry: "p4m", stars: [], regions: ["Morocco"], kind: "repeats", records: 1, first: null, thumb: "", ...o });
const all = [e("a", { title: "Bou Inania Madrasah, Fez", stars: [8, 16] }), e("b", { regions: ["Spain"], symmetry: "p6m" }),
             e("c", { title: "Médersa", stars: [12] })];

test("filters combine", () => {
  expect(filterIndex(all, { region: "Morocco", star: 8 }).map(x => x.id)).toEqual(["a"]);
  expect(filterIndex(all, { text: "medersa" }).map(x => x.id)).toEqual(["c"]);
  expect(filterIndex(all, {})).toHaveLength(3);
});
test("facets count, most frequent first", () => {
  expect(facets(all).regions).toEqual([["Morocco", 2], ["Spain", 1]]);
});
