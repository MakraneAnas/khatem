/** The pattern for a laser cutter: an SVG in millimetres, with one closed path for each piece. Each colour is a layer,
 * since each is cut from a sheet of its own. */
import { fits, heading, scaleOf, type Size } from "./export";
import type { Pattern, Point } from "./draw";
import { hair, pieces } from "./pieces";
import { inset, lines } from "./shapes";

export type Cut = Size & { jointMm: number, kerfMm: number, engrave: boolean };

/** Laser programs tell layers apart by their line colour, so each has its own: black for engraving, then these. */
const LINES = ["#ff0000", "#0000ff", "#00a000", "#ff8000", "#ff00ff", "#00c0c0", "#a00000", "#0000a0", "#a0a000", "#800080", "#808080",
  "#c08000", "#00a0ff", "#ff80c0", "#408040", "#8080ff"];
const lineOf = (k: number): string => LINES[k] ?? `#${(0x101010 + k * 0x3b1f0b & 0xffffff).toString(16).padStart(6, "0")}`;

const num = (v: number): string => String(Math.round(v * 1000) / 1000 + 0);
const path = (p: Point[], end: string): string => `<path d="M${p.map(([x, y]) => `${num(x)} ${num(y)}`).join("L")}${end}"/>`;

/** The file, how many pieces it cuts, and how many are thinner than the joint, so that nothing of them would be left. */
export function laserSvg(p: Pattern, o: Cut): { text: string, cut: number, lost: number } {
  if (!(o.jointMm >= 0) || !(o.kerfMm >= 0)) throw new Error("The joint and the kerf must be 0 or more.");
  if (o.jointMm < o.kerfMm) throw new Error("The joint can't be thinner than the kerf: the laser would cut into the neighbours.");
  fits(p, o);
  const all = pieces(p, o), sheets = p.groups.map((): string[] => []), board = [[0, 0], [o.widthMm, 0], [o.widthMm, o.heightMm], [0, o.heightMm]] as Point[];
  let cut = 0, lost = 0;
  for (const { g, pts } of all) {
    if (!inset(pts, o.jointMm / 2).length) { lost++; continue; }
    for (const part of inset(pts, (o.jointMm - o.kerfMm) / 2)) { sheets[g].push(path(part, "Z")); cut++; }
  }
  const layers: [string, string[]][] = sheets.map((some, g): [string, string[]] => [`Cut: colour ${g + 1}, ${p.groups[g]}`, some]);
  if (o.engrave) layers.unshift(["Cut: base board", [path(board, "Z")]]);
  const drawn = layers.map(([name, some], k) => some.length ? layer(name, lineOf(k), some) : "");
  if (o.engrave) drawn.unshift(layer("Engrave: the joints on the base board", "#000000", lines(all.map(q => q.pts), hair(scaleOf(p, o))).map(l => path(l, ""))));
  const about = `Each colour is a layer, to cut from its own sheet. Joint ${num(o.jointMm)} mm, kerf ${num(o.kerfMm)} mm: the paths allow for both.`;
  return { cut, lost, text: `<?xml version="1.0" encoding="UTF-8"?>\n<svg xmlns="http://www.w3.org/2000/svg" xmlns:inkscape="http://www.inkscape.org/namespaces/inkscape" ` +
    `width="${num(o.widthMm)}mm" height="${num(o.heightMm)}mm" viewBox="0 0 ${num(o.widthMm)} ${num(o.heightMm)}">${heading(p, about)}${drawn.join("")}\n</svg>\n` };
}

const layer = (name: string, line: string, paths: string[]): string =>
  `\n<g inkscape:groupmode="layer" inkscape:label="${name}" fill="none" stroke="${line}" stroke-width="0.1">\n${paths.join("\n")}\n</g>`;
