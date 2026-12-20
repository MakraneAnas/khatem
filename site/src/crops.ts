/** A photo cut into the squares the network looks at. The same arithmetic as src/khatem/phone.py and crops.py. */
import { around, measure, round, straighten, type Corner, type Pixels } from "./frame";

/** The numbers of model.json: crop sizes (fractions of the view's short side), at most how many of a size along a side,
 * the least side in pixels, a crop's side for the network, the frame's longer side, the photo's, crops per batch. */
export type Recipe = { sizes: number[], most: number, least: number, input: number, longest: number, keep: number, batch: number };
export type Square = [x: number, y: number, side: number];
type Rect = [x: number, y: number, w: number, h: number];
/** A photo's longer side is brought down to this when it is opened: the recipe's `keep`, needed before the recipe is there. */
export const KEEP = 4096;

/** A test image that Python makes too: slanted ramps, one per colour, over a checkerboard of 16 pixels. */
export function made(w: number, h: number, n = 0): Pixels {
  const data = new Uint8ClampedArray(w * h * 4);
  for (let y = 0, o = 0; y < h; y++) for (let x = 0; x < w; x++, o += 4) {
    for (let c = 0; c < 3; c++) data[o + c] = (3 * x + 5 * y + 80 * c + 60 * ((x >> 4) + (y >> 4) & 1) + 17 * n) % 256;
    data[o + 3] = 255;
  }
  return { width: w, height: h, data };
}

/** OpenCV's cubic weights, for the four samples around a point `t` past the second. */
function cubic(t: number): number[] {
  const A = -0.75, u = t + 1, v = 1 - t;
  const a = ((A * u - 5 * A) * u + 8 * A) * u - 4 * A, b = ((A + 2) * t - (A + 3)) * t * t + 1, c = ((A + 2) * v - (A + 3)) * v * v + 1;
  return [a, b, c, 1 - a - b - c];
}

/** Which of n samples make each of m, and with what weights, for `count` of the m from `first`: `width` samples for each.
 * Fewer out than in, each takes its exact share of the line. As many or more, the cubic curve, with the edges repeated. */
function taps(n: number, m: number, first: number, count: number): { width: number, at: Int32Array, weight: Float64Array } {
  const ratio = n / m, shrink = m < n, width = shrink ? Math.ceil(ratio) + 1 : 4;
  const at = new Int32Array(count * width), weight = new Float64Array(count * width);
  for (let i = 0; i < count; i++) {
    const from = shrink ? (first + i) * ratio : (first + i + 0.5) * ratio - 0.5, k = Math.floor(from), curve = shrink ? null : cubic(from - k);
    for (let j = 0; j < width; j++) {
      const s = curve ? k - 1 + j : k + j;
      at[i * width + j] = Math.min(n - 1, Math.max(0, s));
      weight[i * width + j] = curve ? curve[j] : Math.max(0, Math.min(from + ratio, s + 1) - Math.max(from, s)) / ratio;
    }
  }
  return { width, at, weight };
}

/** A rectangle of a picture, resized to w x h, or only the `part` of that result. Reads each row it needs once, so a
 * large photo needs little memory. */
export function resize(p: Pixels, from: Rect, w: number, h: number, part: Rect = [0, 0, w, h]): Pixels {
  const [x0, y0, wide, high] = from, [, , W, H] = part, { data } = p, out = new Uint8ClampedArray(W * H * 4);
  const across = taps(wide, w, part[0], W), down = taps(high, h, part[1], H);
  const lines = Array.from({ length: down.width }, () => ({ row: -1, rgb: new Float64Array(W * 3) }));   // the last rows read
  const read = (row: number): Float64Array => {
    const line = lines[row % lines.length];
    if (line.row === row) return line.rgb;
    line.row = row;
    const start = (y0 + row) * p.width + x0;
    for (let i = 0, t = 0; i < W; i++) {
      let r = 0, g = 0, b = 0;
      for (let j = 0; j < across.width; j++, t++) {
        const q = (start + across.at[t]) * 4, v = across.weight[t];
        r += data[q] * v; g += data[q + 1] * v; b += data[q + 2] * v;
      }
      line.rgb[i * 3] = r; line.rgb[i * 3 + 1] = g; line.rgb[i * 3 + 2] = b;
    }
    return line.rgb;
  };
  const sum = new Float64Array(W * 3);
  for (let i = 0, t = 0, o = 0; i < H; i++) {
    sum.fill(0);
    for (let j = 0; j < down.width; j++, t++) {
      const v = down.weight[t];
      if (v === 0) continue;
      const rgb = read(down.at[t]);
      for (let k = 0; k < sum.length; k++) sum[k] += rgb[k] * v;
    }
    for (let k = 0; k < sum.length; k += 3, o += 4) {
      out[o] = Math.floor(sum[k] + 0.5); out[o + 1] = Math.floor(sum[k + 1] + 0.5); out[o + 2] = Math.floor(sum[k + 2] + 0.5);
      out[o + 3] = 255;
    }
  }
  return { width: W, height: H, data: out };
}

/** The frame as the network sees it: the photo is shrunk first, so the frame's longer side is at most `longest`, then
 * the frame is straightened. Without corners, the whole photo, shrunk. */
export function view(p: Pixels, c: Corner[] | null, longest: number): Pixels {
  const side = Math.max(...(c ? measure(c, p.width, p.height) : [p.width, p.height])), f = longest / side;
  if (f >= 1) return c ? straighten(p, c) : p;
  const all: Rect = [0, 0, p.width, p.height], w = Math.max(1, round(p.width * f)), h = Math.max(1, round(p.height * f));
  if (!c) return resize(p, all, w, h);
  const part = around(c, w, h);   // a small frame on a large photo would take ten times longer with all of it
  return straighten(resize(p, all, w, h, part), c, { x: part[0], y: part[1], w, h });
}

/** The squares of a w x h view: several sizes, spread over it. */
export function boxes(w: number, h: number, r: Recipe): Square[] {
  const short = Math.min(w, h), out: Square[] = [];
  for (const f of r.sizes) {
    const side = Math.trunc(short * f);
    if (side < r.least) continue;
    const places = (room: number): number[] => {
      const n = Math.max(1, Math.min(r.most, round(room / (side * 0.5)) + 1));
      return Array.from({ length: n }, (_, i) => i === 0 ? 0 : i === n - 1 ? room : Math.trunc(i * (room / (n - 1))));
    };
    for (const y of places(h - side)) for (const x of places(w - side)) out.push([x, y, side]);
  }
  return out;
}

/** The squares, each `size` pixels wide, written to `out` as the network takes them: (n, 3, size, size), in 0..1. */
export function cut(p: Pixels, squares: Square[], size: number, out: Float32Array): void {
  const plane = size * size;
  squares.forEach(([x, y, side], n) => {
    const { data } = resize(p, [x, y, side, side], size, size);
    for (let i = 0, o = n * 3 * plane; i < plane; i++, o++) {
      out[o] = data[i * 4] / 255; out[o + plane] = data[i * 4 + 1] / 255; out[o + 2 * plane] = data[i * 4 + 2] / 255;
    }
  });
}
