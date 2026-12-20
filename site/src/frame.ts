/** A frame: four corners around one pattern on a photo, and that part of the photo straightened upright. The same
 * arithmetic as src/khatem/photos/frame.py, so the phone sees what the scores were measured on. */

export type Corner = [x: number, y: number];                                                        // fractions of the upright photo
export type Pixels = { width: number, height: number, data: Uint8ClampedArray<ArrayBuffer> };       // RGBA, as ImageData

const MIN_SIDE = 160, MAX_SIDE = 1600;
/** How many times longer than wide a frame may be: past 14 times no crop of it is big enough to read. */
const THIN = 10;

/** Python's round, for numbers from 0: a half goes to the even number. */
export function round(v: number): number {
  const r = Math.round(v);
  return r - v === 0.5 && r % 2 === 1 ? r - 1 : r;
}

/** The four corners clockwise on screen (y grows downwards), from the one with the smallest x + y. */
export function order(c: Corner[]): Corner[] {
  const cx = c.reduce((s, p) => s + p[0], 0) / 4, cy = c.reduce((s, p) => s + p[1], 0) / 4;
  const turn = ([x, y]: Corner) => Math.atan2(y - cy, x - cx);
  const p = [...c].sort((a, b) => turn(a) - turn(b));
  let start = 0;
  p.forEach(([x, y], i) => { if (x + y < p[start][0] + p[start][1]) start = i; });
  return [...p.slice(start), ...p.slice(0, start)];
}

/** The corners in pixels, in order, rounded to 32 bits as OpenCV takes them. */
const pixels = (c: Corner[], w: number, h: number): Corner[] =>
  order(c).map(([x, y]) => [Math.fround(x * w), Math.fround(y * h)]);

/** The vector of each side, from its corner to the next. */
const sides = (p: Corner[]): Corner[] => p.map(([x, y], i) => [p[(i + 1) % 4][0] - x, p[(i + 1) % 4][1] - y]);

/** The frame's own width and height in pixels on a w x h photo: the means of its opposite sides. */
export function measure(c: Corner[], w: number, h: number): [number, number] {
  const s = sides(pixels(c, w, h)).map(([x, y]) => Math.sqrt(x * x + y * y));
  return [(s[0] + s[2]) / 2, (s[1] + s[3]) / 2];
}

/** The size the frame is straightened to: its own, scaled whole to fit between 160 and 1600 pixels. */
export function shape(c: Corner[], w: number, h: number): [number, number] {
  const [fw, fh] = measure(c, w, h), longer = Math.max(fw, fh), shorter = Math.min(fw, fh);
  const f = longer > MAX_SIDE ? MAX_SIDE / longer : shorter < MIN_SIDE ? Math.min(MIN_SIDE / shorter, MAX_SIDE / longer) : 1;
  return [Math.max(1, round(fw * f)), Math.max(1, round(fh * f))];
}

/** The part of a w x h photo that `straighten` reads for this frame: x, y, width and height. */
export function around(c: Corner[], w: number, h: number): [number, number, number, number] {
  const span = (v: number[], most: number): [number, number] => {
    const from = Math.max(0, Math.floor(Math.min(...v)) - 1);
    return [from, Math.min(most, Math.floor(Math.max(...v)) + 3) - from];
  };
  const [x, wide] = span(c.map(p => p[0] * w), w), [y, high] = span(c.map(p => p[1] * h), h);
  return [x, y, wide, high];
}

/** The frame, warped upright: each pixel mixes the four around its place on the photo, the photo's edges repeated. `p` may
 * hold only a part of the photo (see `around`): `of` then says where it starts, and the whole photo's size. */
export function straighten(p: Pixels, c: Corner[], of = { x: 0, y: 0, w: p.width, h: p.height }): Pixels {
  const { w, h } = of, { data } = p, [W, H] = shape(c, w, h), out = new Uint8ClampedArray(W * H * 4);
  const [[x0, y0], [x1, y1], [x2, y2], [x3, y3]] = pixels(c, w, h);
  // the perspective from the unit square to the frame: x = (a·u + b·v + x0) / (g·u + k·v + 1), and y with d and e
  const px = x1 - x2, py = y1 - y2, qx = x3 - x2, qy = y3 - y2, sx = x0 - x1 + x2 - x3, sy = y0 - y1 + y2 - y3;
  const det = px * qy - qx * py, g = (sx * qy - qx * sy) / det, k = (px * sy - sx * py) / det;
  const a = x1 - x0 + g * x1, b = x3 - x0 + k * x3, d = y1 - y0 + g * y1, e = y3 - y0 + k * y3;
  const across = Math.max(1, W - 1), down = Math.max(1, H - 1);
  for (let Y = 0, o = 0; Y < H; Y++) {
    const v = Y / down;
    for (let X = 0; X < W; X++, o += 4) {
      const u = X / across, z = g * u + k * v + 1, x = (a * u + b * v + x0) / z, y = (d * u + e * v + y0) / z;
      const i = Math.floor(x), j = Math.floor(y), s = x - i, t = y - j;
      const left = Math.min(w - 1, Math.max(0, i)) - of.x, right = Math.min(w - 1, Math.max(0, i + 1)) - of.x;
      const top = (Math.min(h - 1, Math.max(0, j)) - of.y) * p.width, bottom = (Math.min(h - 1, Math.max(0, j + 1)) - of.y) * p.width;
      const tl = (top + left) * 4, tr = (top + right) * 4, bl = (bottom + left) * 4, br = (bottom + right) * 4;
      for (let q = 0; q < 3; q++) {
        const above = data[tl + q] * (1 - s) + data[tr + q] * s, below = data[bl + q] * (1 - s) + data[br + q] * s;
        out[o + q] = Math.floor(above * (1 - t) + below * t + 0.5);
      }
      out[o + 3] = 255;
    }
  }
  return { width: W, height: H, data: out };
}

/** Why this frame can't be read on a w x h photo, in words, or null when it can. */
export function problem(c: Corner[], w: number, h: number): string | null {
  const e = sides(pixels(c, w, h));
  if (!e.every(([x, y], i) => x * e[(i + 1) % 4][1] - y * e[(i + 1) % 4][0] > 0)) {
    return "One corner is inside the other three. Pull it out.";
  }
  const shortest = round(Math.min(...e.map(([x, y]) => Math.sqrt(x * x + y * y))));
  if (shortest < MIN_SIDE) {
    return `This frame is too small: its shortest side is ${shortest} pixels, and Khatem needs ${MIN_SIDE}. ` +
      "Make it bigger, or take the photo from closer.";
  }
  const [W, H] = shape(c, w, h);
  return Math.max(W, H) > THIN * Math.min(W, H) ? "This frame is too long and thin. Frame a shorter stretch of it." : null;
}
