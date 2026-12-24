import { expect, test } from "vitest";
import type { Pattern } from "./draw";
import { star, unit } from "./fixtures";
import { MAX_PIECES, glb } from "./glb";

const size = { widthMm: 300, heightMm: 200, cellMm: 50, jointMm: 1, thickMm: 5 };
type Solid = { name?: string, mesh: number, material: string, at: number[][], faces: number[][] };

/** The file taken apart: its JSON, and each object's points, where they are in the scene, and faces. */
function open(file: ArrayBuffer): { json: any, solids: Solid[], pieces: Solid[] } {
  const v = new DataView(file), length = v.getUint32(12, true), json = JSON.parse(new TextDecoder().decode(new Uint8Array(file, 20, length)));
  const threes = (accessor: number): number[][] => {
    const { bufferView, byteOffset = 0, componentType, count, type } = json.accessors[accessor], n = type === "VEC3" ? count : count / 3;
    const start = 28 + length + (json.bufferViews[bufferView].byteOffset ?? 0) + byteOffset;
    const read = (i: number): number => componentType === 5126 ? v.getFloat32(start + 4 * i, true) : v.getUint16(start + 2 * i, true);
    return Array.from({ length: n }, (_, i) => [0, 1, 2].map(k => read(3 * i + k)));
  };
  const solids = json.nodes.filter((n: any) => n.mesh !== undefined).map((n: any): Solid => {
    const { attributes, indices, material } = json.meshes[n.mesh].primitives[0], [dx, dy, dz] = n.translation ?? [0, 0, 0];
    return { name: n.name, mesh: n.mesh, material: json.materials[material].name, faces: threes(indices), at: threes(attributes.POSITION).map(([x, y, z]) => [x + dx, y + dy, z + dz]) };
  });
  return { json, solids, pieces: solids.filter((s: Solid) => s.name !== "Bed") };
}
const range = (some: Solid[], axis: number): number[] => { const all = some.flatMap(s => s.at.map(q => q[axis])); return [Math.min(...all), Math.max(...all)]; };
const near = (got: number[], want: number[]): void => got.forEach((v, i) => expect(v).toBeCloseTo(want[i], 6));

test("a glTF 2.0 file, each part padded to 4 bytes", () => {
  const { file } = glb(star, size), v = new DataView(file), length = v.getUint32(12, true);
  expect([v.getUint32(0, true), v.getUint32(4, true), v.getUint32(8, true)]).toEqual([0x46546c67, 2, file.byteLength]);
  expect([v.getUint32(16, true), length % 4]).toEqual([0x4e4f534a, 0]);
  expect([v.getUint32(20 + length, true) + 28 + length, v.getUint32(24 + length, true)]).toEqual([file.byteLength, 0x004e4942]);
  const { json } = open(file);
  expect(json.asset.version).toBe("2.0"); expect(json.buffers[0].byteLength).toBe(v.getUint32(20 + length, true));
});
test("true to size, in metres, lying flat with its face up", () => {
  const { pieces, solids } = open(glb(unit, size).file), bed = solids.filter(s => s.name === "Bed");
  near(range(pieces, 0), [.0005, .2995]); near(range(pieces, 1), [0, .005]); near(range(pieces, 2), [.0005, .1995]);   // half a joint inside
  near(range(bed, 0), [0, .3]); near(range(bed, 1), [-.001, .004]); near(range(bed, 2), [0, .2]);
});
test("what is at the top of the drawing is at the back", () => {
  const two: Pattern = { ...unit, kind: "drawn", cell: [], groups: ["#111111", "#222222"], tiles: [0, 1].map(g => ({ g, pts: [[g / 2, g / 2], [g / 2 + .5, g / 2], [g / 2 + .5, g / 2 + .5], [g / 2, g / 2 + .5]] })) };
  const [first, second] = open(glb(two, size).file).pieces;
  expect(range([first], 0)[1]).toBeLessThan(range([second], 0)[0]); expect(range([first], 2)[1]).toBeLessThan(range([second], 2)[0]);
});
test("a material for each colour, in linear light, and the bed's own", () => {
  const { json } = open(glb({ ...star, groups: ["#ffffff", "#808080"], ground: "#ff0000" }, size).file);
  expect(json.materials.map((m: any) => m.name)).toEqual(["Colour 1, #ffffff", "Colour 2, #808080", "Bed"]);
  const [white, grey, bed] = json.materials.map((m: any) => m.pbrMetallicRoughness.baseColorFactor);
  near(white, [1, 1, 1, 1]); near(bed, [1, 0, 0, 1]);
  expect(grey[0]).toBeCloseTo(.2159, 3);
});
test("each piece is closed, and its outside faces out", () => {
  for (const { at, faces } of open(glb(star, { ...size, cellMm: 90 }).file).solids) {
    const edges = faces.flatMap(f => f.map((a, i) => `${a}>${f[(i + 1) % 3]}`));
    expect(new Set(edges).size).toBe(edges.length);
    for (const e of edges) expect(edges).toContain(e.split(">").reverse().join(">"));
    const volume = faces.reduce((s, f) => { const [a, b, c] = f.map(i => at[i]); return s + (a[0] * (b[1] * c[2] - b[2] * c[1]) - a[1] * (b[0] * c[2] - b[2] * c[0]) + a[2] * (b[0] * c[1] - b[1] * c[0])) / 6; }, 0);
    expect(volume).toBeGreaterThan(0);
  }
});
test("copies of a tile share one mesh", () => {
  const { file, pieces, lost } = glb(unit, size), { json } = open(file);
  expect([pieces, lost]).toEqual([24, 0]);
  expect(json.meshes).toHaveLength(2);                 // the tile's and the bed's
  expect(json.nodes).toHaveLength(26);                 // and what holds them all
  expect(json.scenes[0].nodes).toHaveLength(1);
});
test("a tile painted on another sits higher", () => {
  const over: Pattern = { ...unit, groups: ["#111111", "#222222"], tiles: [unit.tiles[0], { g: 1, pts: [[.2, .2], [.8, .2], [.8, .8], [.2, .8]] }] };
  const { pieces } = open(glb(over, size).file);
  near(range(pieces.filter(s => s.material.startsWith("Colour 1")), 1), [0, .005]);
  near(range(pieces.filter(s => s.material.startsWith("Colour 2")), 1), [.00125, .00625]);
});
test("the name, the page, the credit and the licence travel with it", () => {
  const { json } = open(glb(unit, size).file), root = json.nodes[json.scenes[0].nodes[0]];
  expect(json.asset.copyright).toContain(unit.credit); expect(json.asset.copyright).toContain("No commercial use");
  expect(root.name).toBe(unit.title);
  expect(root.extras).toEqual({ pattern: unit.id, page: unit.page, credit: unit.credit, licence: "https://creativecommons.org/licenses/by-nc-sa/2.0/" });
});
test("what can't be made is refused, and what is thinner than the joint is counted", () => {
  expect(() => glb(unit, { ...size, thickMm: 0 })).toThrow("The thickness must be more than 0");
  expect(() => glb(unit, { ...size, jointMm: -1 })).toThrow("The joint must be 0 or more");
  expect(() => glb(unit, { ...size, cellMm: 1 })).toThrow(/tiles: make the tiles bigger/);
  expect(MAX_PIECES).toBeGreaterThan(2000);
  expect(glb(unit, { ...size, jointMm: 60 })).toMatchObject({ pieces: 0, lost: 24 });
});
