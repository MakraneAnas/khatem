/** The pattern in 3D, as a binary glTF, which Blender opens: each tile a piece of its own, in a colour's material, in metres,
 * lying flat with its face up. Copies of a tile share one mesh. */
import { bounds, type Pattern, type Point } from "./draw";
import { about, fits, type Size } from "./export";
import { LICENCE } from "./html";
import { levels, pieces } from "./pieces";
import { bevelled, inset, triangles } from "./shapes";

export type Solid = Size & { jointMm: number, thickMm: number };

/** Blender makes an object of each piece: it opens this many copies of a few hundred shapes in ten seconds. */
export const MAX_PIECES = 20000;

const BED = "#cfc8ba";   // plaster, unless a background was chosen

/** Its points, three numbers each, and its faces, three points each, which turn left when they are seen from outside. */
type Mesh = { at: number[], faces: number[] };

/** A flat shape in millimetres made thick, from the height `low` to `high`, with the edge of its face cut off by `bevel`. The
 * drawing's x and y become x and z, so what is at the top of the drawing is at the back. */
function thick(pts: Point[], low: number, high: number, bevel: number): Mesh {
  const n = pts.length, face = bevel ? bevelled(pts, bevel) : pts, top = triangles(face), faces = triangles(pts);
  const rings: [Point[], number][] = [[pts, low], ...(bevel ? [[pts, high - bevel] as [Point[], number]] : []), [face, high]], up = (rings.length - 1) * n;
  for (let i = 0; i < top.length; i += 3) faces.push(up + top[i], up + top[i + 2], up + top[i + 1]);
  for (let ring = 0; ring < up; ring += n) for (let i = 0; i < n; i++) {
    const a = ring + i, b = ring + (i + 1) % n;
    faces.push(b, a, a + n, b, a + n, b + n);
  }
  return { at: rings.flatMap(([ring, y]) => ring.flatMap(([x, z]) => [x / 1000, y / 1000, z / 1000])), faces };
}

/** "#808080" as the format wants it: the share of the light, not of the screen's scale. */
const light = (hex: string): number[] => [1, 3, 5].map(i => parseInt(hex.slice(i, i + 2), 16) / 255).map(v => v <= .04045 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4);
const material = (name: string, hex: string, rough: number): object =>
  ({ name, pbrMetallicRoughness: { baseColorFactor: [...light(hex).map(v => Math.round(v * 1e6) / 1e6), 1], metallicFactor: 0, roughnessFactor: rough } });

/** The file, how many pieces it holds, and how many are thinner than the joint, so that nothing of them would be left. */
export function glb(p: Pattern, o: Solid): { file: ArrayBuffer, pieces: number, lost: number } {
  if (!(o.jointMm >= 0)) throw new Error("The joint must be 0 or more.");
  if (!(o.thickMm > 0)) throw new Error("The thickness must be more than 0.");
  fits(p, o, MAX_PIECES);
  const meshes: { mesh: Mesh, name: string, material: number }[] = [], nodes: object[] = [];
  const bed = p.groups.length, up = levels(p), T = o.thickMm;
  /** The parts of a shape once it gave half the joint, each around its own middle. */
  const solid = (pts: Point[], g: number, of: number): { mesh: number, middle: Point }[] => inset(pts, o.jointMm / 2).map(part => {
    const [x0, y0, x1, y1] = bounds([{ g, pts: part }]), middle: Point = [(x0 + x1) / 2, (y0 + y1) / 2];
    return { middle, mesh: meshes.push({ mesh: thick(part.map(([x, y]) => [x - middle[0], y - middle[1]]), 0, T, T / 10), name: `Tile ${of + 1}`, material: g }) - 1 };
  });
  const whole = new Map<number, ReturnType<typeof solid>>();
  let made = 0, lost = 0;
  for (const q of pieces(p, o)) {
    const [dx, dy] = q.at, parts = q.whole && whole.get(q.of) || solid(q.pts.map(([x, y]) => [x - dx, y - dy]), q.g, q.of);
    if (q.whole) whole.set(q.of, parts);
    if (!parts.length) lost++;
    for (const { mesh, middle } of parts) { nodes.push({ mesh, translation: metres(middle[0] + dx, up[q.of] * T / 4, middle[1] + dy) }); made++; }
  }
  const { widthMm: w, heightMm: h } = o;
  nodes.push({ name: "Bed", mesh: meshes.push({ mesh: thick([[0, 0], [w, 0], [w, h], [0, h]], -T / 5, .8 * T, 0), name: "Bed", material: bed }) - 1 });
  const root = nodes.push({ name: p.title, children: nodes.map((_, i) => i), extras: { pattern: p.id, page: p.page, credit: p.credit, licence: LICENCE } }) - 1;
  const materials = [...p.groups.map((hex, g) => material(`Colour ${g + 1}, ${hex}`, hex, .3)), material("Bed", p.ground ?? BED, .95)];
  return { file: pack(meshes, { asset: { version: "2.0", generator: "Khatem", copyright: about(p) }, scene: 0, scenes: [{ name: p.title, nodes: [root] }], nodes, materials }), pieces: made, lost };
}

const metres = (...mm: number[]): number[] => mm.map(v => Math.round(v * 1e4) / 1e7);

/** The meshes' numbers and the rest of the scene, put into one file. */
function pack(meshes: { mesh: Mesh, name: string, material: number }[], scene: object): ArrayBuffer {
  const points = new Float32Array(meshes.flatMap(m => m.mesh.at)), corners = new Uint16Array(meshes.flatMap(m => m.mesh.faces));
  const accessors: object[] = [], list: object[] = [];
  let at = 0, corner = 0;
  for (const { mesh, name, material } of meshes) {
    const some = points.subarray(at, at + mesh.at.length), axis = (k: number): number[] => Array.from(some.filter((_, i) => i % 3 === k));
    const [x, y, z] = [axis(0), axis(1), axis(2)];
    list.push({ name, primitives: [{ attributes: { POSITION: accessors.length }, indices: accessors.length + 1, material }] });
    accessors.push({ bufferView: 0, byteOffset: 4 * at, componentType: 5126, count: some.length / 3, type: "VEC3", min: [x, y, z].map(v => Math.min(...v)), max: [x, y, z].map(v => Math.max(...v)) },
      { bufferView: 1, byteOffset: 2 * corner, componentType: 5123, count: mesh.faces.length, type: "SCALAR" });
    at += mesh.at.length; corner += mesh.faces.length;
  }
  const four = (n: number): number => Math.ceil(n / 4) * 4, bin = four(points.byteLength + corners.byteLength);
  const json = new TextEncoder().encode(JSON.stringify({ ...scene, meshes: list, accessors, buffers: [{ byteLength: bin }],
    bufferViews: [{ buffer: 0, byteOffset: 0, byteLength: points.byteLength, target: 34962 }, { buffer: 0, byteOffset: points.byteLength, byteLength: corners.byteLength, target: 34963 }] }));
  const file = new ArrayBuffer(28 + four(json.length) + bin), bytes = new Uint8Array(file), start = 28 + four(json.length);
  new Uint32Array(file, 0, 5).set([0x46546c67, 2, file.byteLength, four(json.length), 0x4e4f534a]);   // every machine a browser runs on writes the low byte first
  bytes.set(json, 20); bytes.fill(0x20, 20 + json.length, start - 8);
  new Uint32Array(file, start - 8, 2).set([bin, 0x004e4942]);
  new Float32Array(file, start, points.length).set(points);
  new Uint16Array(file, start + points.byteLength, corners.length).set(corners);
  return file;
}
