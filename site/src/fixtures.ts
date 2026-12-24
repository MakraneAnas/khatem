import type { Pattern, Point } from "./draw";

export const unit: Pattern = { id: "data5/J09A", title: "Owen Jones, Plate IX(8)", page: "https://tilingsearch.mit.edu/HTML/data5/J09A.html",
  symmetry: "p4m", stars: [], regions: ["Egypt"], kind: "repeats", cell: [[1, 0], [0, 1]], groups: ["#1f4e8c"],
  tiles: [{ g: 0, pts: [[0, 0], [1, 0], [1, 1], [0, 1]] }], records: [],
  credit: "Tiling Database, Brian Wichmann, MIT Libraries and Aga Khan Documentation Center, CC BY-NC-SA 2.0" };

const TIP = .5, NOTCH = .5 * Math.cos(Math.PI / 4) / Math.cos(Math.PI / 8), S = .5 - Math.SQRT1_2 / 2;
const turned = ([x, y]: Point, quarters: number): Point => quarters ? turned([-y, x], quarters - 1) : [x, y];

/** Stars of eight points touching at their tips, and the crosses between them: together they fill the plane. */
export const star: Pattern = { ...unit, id: "data0/STAR", title: "Stars and crosses", stars: [8], groups: ["#16307c", "#f4f1e6"], tiles: [
  { g: 0, pts: Array.from({ length: 16 }, (_, k): Point => {
    const r = k % 2 ? NOTCH : TIP, a = k * Math.PI / 8;
    return [.5 + r * Math.cos(a), .5 + r * Math.sin(a)];
  }) },
  { g: 1, pts: [0, 1, 2, 3].flatMap(q => ([[.5, 0], [.5 - S, S], [S, S], [S, .5 - S]] as Point[]).map(p => turned(p, q))) },
] };
