/** The polygon work behind the laser and 3D files. Points come as in the library: y down, and every tile's area positive,
 * so a side's inside is always on the same hand. Sizes are in millimetres. */
import type { Box, Point } from "./draw";

const NEAR = 1e-7;   // two points closer than this are one
const HAIR = .02;    // the drawings are rounded, so two tiles meet to within about this

export function area(p: Point[]): number {
  let s = 0;
  for (let i = 0, j = p.length - 1; i < p.length; j = i++) s += p[j][0] * p[i][1] - p[i][0] * p[j][1];
  return s / 2;
}

/** Without the points that do nothing: doubles, points on a straight side, and spikes of no width. */
function clean(p: Point[]): Point[] {
  const q = p.slice();
  for (let i = 0, kept = 0; q.length > 2 && kept < q.length;) {
    const n = q.length, a = q[(i + n - 1) % n], b = q[i % n], c = q[(i + 1) % n];
    const ux = b[0] - a[0], uy = b[1] - a[1], vx = c[0] - b[0], vy = c[1] - b[1];
    if (Math.abs(ux * vy - uy * vx) <= NEAR * Math.max(Math.hypot(ux, uy), Math.hypot(vx, vy))) {
      q.splice(i % n, 1); kept = 0; i = (i + n - 1) % n;
      i %= q.length;
    } else { i = (i + 1) % n; kept++; }
  }
  return q.length > 2 ? q : [];
}

/** The parts of a polygon where nx·x + ny·y + c is positive. Each stretch of the outline on that side comes in over the
 * line and goes out over it. Sorted along the line, a way out and the next way in belong together, so a tile that isn't
 * convex falls into real parts, not into parts joined by a strip of no width. */
function half(p: Point[], nx: number, ny: number, c: number): Point[][] {
  const d = p.map(([x, y]) => { const v = nx * x + ny * y + c; return Math.abs(v) < NEAR ? 0 : v; });
  if (d.every(v => v >= 0)) return [p];
  if (d.every(v => v <= 0)) return [];
  const runs: Point[][] = [], start = d.findIndex(v => v < 0);
  for (let k = 1; k <= p.length; k++) {
    const i = (start + k - 1) % p.length, j = (start + k) % p.length;
    const cross = (): Point => { const t = d[i] / (d[i] - d[j]); return [p[i][0] + t * (p[j][0] - p[i][0]), p[i][1] + t * (p[j][1] - p[i][1])]; };
    if (d[i] < 0 && d[j] >= 0) runs.push(d[j] > 0 ? [cross()] : []);
    if (d[j] >= 0) runs.at(-1)!.push(p[j]);
    if (d[i] > 0 && d[j] < 0) runs.at(-1)!.push(cross());
  }
  const along = ([x, y]: Point): number => ny * x - nx * y, order = runs.map((_, i) => i);
  const outs = [...order].sort((a, b) => along(runs[a].at(-1)!) - along(runs[b].at(-1)!));
  const ins = [...order].sort((a, b) => along(runs[a][0]) - along(runs[b][0]));
  const after = new Map(outs.map((run, k) => [run, ins[k]])), parts: Point[][] = [];
  for (const first of order) {
    const part: Point[] = [];
    for (let run = first; after.has(run);) { part.push(...runs[run]); const to = after.get(run)!; after.delete(run); run = to; }
    const q = clean(part);
    if (area(q) > NEAR) parts.push(q);
  }
  return parts;
}

/** The parts of a polygon inside a box whose corner is at 0, 0. */
export function clip(pts: Point[], box: Box): Point[][] {
  let parts = [pts];
  for (const [nx, ny, c] of [[1, 0, 0], [-1, 0, box.w], [0, 1, 0], [0, -1, box.h]]) parts = parts.flatMap(p => half(p, nx, ny, c));
  return parts;
}

type Event = { t: number, corner: number, side: number };   // side -1: the side that starts at the corner shrank to nothing

/** How each corner moves when every side moves in at speed 1, and what happens first: a side shrinks to nothing, or a
 * corner that points inwards meets another side. */
function moves(p: Point[]): { v: Point[], first: Event } {
  const n = p.length, first: Event = { t: Infinity, corner: -1, side: -1 };
  const u = p.map((a, i) => { const b = p[(i + 1) % n], l = Math.hypot(b[0] - a[0], b[1] - a[1]); return [(b[0] - a[0]) / l, (b[1] - a[1]) / l, l]; });
  const v = p.map((_, i): Point => {
    const a = u[(i + n - 1) % n], b = u[i], k = 1 + a[0] * b[0] + a[1] * b[1];
    return [-(a[1] + b[1]) / k, (a[0] + b[0]) / k];
  });
  const shrink = u.map(([ux, uy], i) => { const w = v[(i + 1) % n]; return (v[i][0] - w[0]) * ux + (v[i][1] - w[1]) * uy; });
  for (let i = 0; i < n; i++) if (shrink[i] > 0 && u[i][2] / shrink[i] < first.t) Object.assign(first, { t: u[i][2] / shrink[i], corner: i, side: -1 });
  for (let i = 0; i < n; i++) {
    const h = (i + n - 1) % n;
    if (u[h][0] * u[i][1] - u[h][1] * u[i][0] >= 0) continue;   // it points outwards
    for (let j = 0; j < n; j++) {
      if (j === i || j === h) continue;
      const [ux, uy, l] = u[j], gap = (p[j][0] - p[i][0]) * uy - (p[j][1] - p[i][1]) * ux, closing = 1 + v[i][0] * uy - v[i][1] * ux;
      if (gap < -NEAR || closing <= 1e-12) continue;
      const t = Math.max(0, gap / closing);
      if (t >= first.t) continue;
      const at = (p[i][0] - p[j][0] + t * (v[i][0] - v[j][0])) * ux + (p[i][1] - p[j][1] + t * (v[i][1] - v[j][1])) * uy;
      if (at > -NEAR && at < l - t * shrink[j] + NEAR) Object.assign(first, { t, corner: i, side: j });
    }
  }
  return { v, first };
}

const moved = (p: Point[], v: Point[], t: number): Point[] => p.map(([x, y], i) => [x + v[i][0] * t, y + v[i][1] * t]);

/** The polygon with every side moved in by `d`, its corners kept sharp. A thin tile vanishes, and one with a narrow neck
 * falls into parts. */
export function inset(pts: Point[], d: number): Point[][] {
  const todo = [{ p: clean(pts), left: d }], done: Point[][] = [];
  while (todo.length) {
    const { p, left } = todo.pop()!;
    if (p.length < 3 || area(p) <= NEAR) continue;
    const { v, first: { t, corner, side } } = moves(p);
    if (t > left) { const q = clean(moved(p, v, left)); if (area(q) > NEAR) done.push(q); continue; }
    const q = moved(p, v, t), more = (some: Point[]) => todo.push({ p: clean(some), left: left - t });
    const from = (i: number, j: number): Point[] => i <= j ? q.slice(i, j + 1) : [...q.slice(i), ...q.slice(0, j + 1)];
    if (side < 0) { q.splice(corner, 1); more(q); } else { more(from(corner, side)); more(from((side + 1) % q.length, corner)); }
  }
  return done;
}

/** Every side moved in by `d`, or by as much as fits: one point for each point, in the same order. */
export function bevelled(pts: Point[], d: number): Point[] {
  const { v, first } = moves(pts);
  return moved(pts, v, Math.min(d, .8 * first.t));
}

const turn = (a: Point, b: Point, c: Point): number => (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]);

/** The polygon in triangles, as indexes of its points, three by three: the fattest corner with nothing in it goes first. */
export function triangles(p: Point[]): number[] {
  const left = p.map((_, i) => i), out: number[] = [];
  while (left.length > 3) {
    let best = -1, most = -Infinity;
    for (let i = 0; i < left.length; i++) {
      const a = p[left[(i + left.length - 1) % left.length]], b = p[left[i]], c = p[left[(i + 1) % left.length]], s = turn(a, b, c);
      const fat = s / ((b[0] - a[0]) ** 2 + (b[1] - a[1]) ** 2 + (c[0] - b[0]) ** 2 + (c[1] - b[1]) ** 2 + (a[0] - c[0]) ** 2 + (a[1] - c[1]) ** 2);
      const free = s > 0 && !left.some(k => {
        const q = p[k];
        return !([a, b, c].some(e => e[0] === q[0] && e[1] === q[1])) && turn(a, b, q) >= 0 && turn(b, c, q) >= 0 && turn(c, a, q) >= 0;
      });
      const worth = free ? fat : fat - 10;   // no free corner, in a tile that crosses itself: the least bad one, and go on
      if (worth > most) { most = worth; best = i; }
    }
    out.push(left[(best + left.length - 1) % left.length], left[best], left[(best + 1) % left.length]);
    left.splice(best, 1);
  }
  return [...out, ...left];
}

/** Every edge of these polygons as open lines, each stretch once, however many tiles share it, and however long each one's
 * own edge is there. Tiles that lie within `hair` of each other touch. */
export function lines(polys: Point[][], hair = HAIR): Point[][] {
  const pts: Point[] = [], cells = new Map<string, number[]>();
  const size = Math.max(4 * hair, polys.reduce((s, p) => s + Math.hypot(p[1][0] - p[0][0], p[1][1] - p[0][1]), 0) / Math.max(1, polys.length));
  const cell = (v: number): number => Math.floor(v / size);
  const around = (x0: number, y0: number, x1: number, y1: number): number[] => {
    const found: number[] = [];
    for (let i = cell(x0 - hair); i <= cell(x1 + hair); i++) for (let j = cell(y0 - hair); j <= cell(y1 + hair); j++) found.push(...cells.get(`${i},${j}`) ?? []);
    return found;
  };
  const point = ([x, y]: Point): number => {
    const same = around(x, y, x, y).find(i => Math.hypot(pts[i][0] - x, pts[i][1] - y) < hair);
    if (same !== undefined) return same;
    const key = `${cell(x)},${cell(y)}`;
    cells.set(key, [...cells.get(key) ?? [], pts.length]);
    return pts.push([x, y]) - 1;
  };
  const rings = polys.map(p => p.map(point)), ways = pts.map((): Set<number> => new Set());
  for (const ring of rings) ring.forEach((a, k) => {
    const b = ring[(k + 1) % ring.length];
    if (a === b) return;
    const [ax, ay] = pts[a], [bx, by] = pts[b], l = Math.hypot(bx - ax, by - ay);
    const on = around(Math.min(ax, bx), Math.min(ay, by), Math.max(ax, bx), Math.max(ay, by))
      .map(i => ({ i, t: ((pts[i][0] - ax) * (bx - ax) + (pts[i][1] - ay) * (by - ay)) / l }))
      .filter(({ i, t }) => i === a || i === b || t > 0 && t < l && Math.abs((pts[i][0] - ax) * (by - ay) - (pts[i][1] - ay) * (bx - ax)) / l < hair)
      .sort((p, q) => p.t - q.t);
    for (let k = 1; k < on.length; k++) { ways[on[k - 1].i].add(on[k].i); ways[on[k].i].add(on[k - 1].i); }
  });
  // From a loose end if there is one, and straight on at each crossing, for as long as there is a way
  const out: Point[][] = [], odd = ways.map((w, i) => w.size % 2 ? i : -1).filter(i => i >= 0);
  for (const start of [...odd, ...pts.keys()]) while (ways[start].size) {
    const line = [start];
    for (let at = start, before = -1; ways[at].size;) {
      const straight = (to: number): number => before < 0 ? 0 : ((pts[to][0] - pts[at][0]) * (pts[at][0] - pts[before][0]) + (pts[to][1] - pts[at][1]) * (pts[at][1] - pts[before][1]))
        / Math.hypot(pts[to][0] - pts[at][0], pts[to][1] - pts[at][1]);
      const to = [...ways[at]].reduce((a, b) => straight(b) > straight(a) ? b : a);
      ways[at].delete(to); ways[to].delete(at);
      line.push(to); before = at; at = to;
    }
    out.push(line.map(i => pts[i]));
  }
  return out;
}
