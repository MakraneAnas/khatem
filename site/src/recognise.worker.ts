/** The worker behind Recogniser: it opens the photo, loads the network, and answers. The photo never leaves it, but for
 * the straightened frame it gives back to the page. */
import type * as Ort from "onnxruntime-web/webgpu";
import { KEEP, boxes, cut, made, view, type Recipe } from "./crops";
import { firstGood, type Engine } from "./engine";
import { NOT_LOADED, RUNTIME, unpack, whole, type Bytes } from "./files";
import type { Corner, Pixels } from "./frame";
import type { Answer, Ask, Reply, Step } from "./recognise";
import { agrees, best, vote } from "./vote";

/** model.json, as src/khatem/phone.py writes it. */
type Model = { file: string, bytes: number, ids: string[], recipe: Recipe, rule: [string, number], threshold: number,
  check: { best: number[], logit: number[] } };
type Runner = { engine: Engine, model: Model, run: (crops: Float32Array) => Promise<Float32Array>, close: () => Promise<void> };

const RUNTIME_BYTES = 7.1e6;   // the runtime's size, for a server that doesn't say it

let root = "", engines: Engine[] = [], photo: Pixels | null = null, loading: Promise<Runner> | null = null, loads = 0;

const reply = (r: Reply): void => postMessage(r);
const step = (stage: Step["stage"], done: number, total: number): void => reply({ step: { stage, done, total } });

/** The page says from when on the network may be fetched. */
let allow = (): void => {};
const allowed = new Promise<void>(done => { allow = done; });

/** The network, loaded once. After a failure the next call starts again. */
const ready = (): Promise<Runner> => loading ??= allowed.then(load).catch(e => { loading = null; throw e; });

async function load(): Promise<Runner> {
  const at = (path: string): string => new URL(path, root).href;
  let model: Model, files: Bytes[], ort: typeof Ort;
  try {
    model = await whole(at("model/model.json"), () => {}, b => JSON.parse(new TextDecoder().decode(b)));
    const size = [0, model.bytes], come = [0, 0];
    files = await Promise.all([RUNTIME.wasm, `model/${model.file}`].map((path, i) => whole(at(path), (n, total) => {
      come[i] = n; size[i] ||= total || RUNTIME_BYTES;
      if (size[0]) step("fetch", Math.min(come[0], size[0]) + come[1], size[0] + size[1]);
    }, unpack)));
    // some browsers remember a script that failed to load: another try needs another address
    ort = await import(/* @vite-ignore */ at(RUNTIME.api) + (loads++ ? `?${loads}` : ""));
  } catch { throw new Error(NOT_LOADED); }

  ort.env.logLevel = "error";
  ort.env.wasm.numThreads = crossOriginIsolated ? Math.min(4, navigator.hardwareConcurrency) : 1;
  ort.env.wasm.wasmPaths = { mjs: at(RUNTIME.threads) };
  ort.env.wasm.wasmBinary = files[0].buffer;
  const { batch, input } = model.recipe;
  const start = async (engine: Engine): Promise<Runner> => {
    const s = await ort.InferenceSession.create(files[1], { executionProviders: [engine], logSeverityLevel: 3 });
    return {
      engine, model, close: () => s.release(),
      run: async x => (await s.run({ crops: new ort.Tensor("float32", x, [batch, 3, input, input]) })).logits.data as Float32Array,
    };
  };
  // Some graphics chips answer, and answer wrongly. Sixteen known images tell, and warm the chip up.
  const known = new Float32Array(batch * 3 * input * input);
  for (let n = 0; n < batch; n++) cut(made(input, input, n), [[0, 0, input]], input, known.subarray(n * 3 * input * input));
  const runner = await firstGood(engines.filter(e => e !== "webgpu" || "gpu" in navigator), start,
    async r => agrees(await r.run(known), model.check), r => r.close());
  if (!runner) throw new Error("Khatem couldn't start in this browser. Try again, or try another browser.");
  return runner;
}

/** Keeps the photo's pixels: upright, on white, as they are in the file, without a change of colours. */
async function open(blob: Blob): Promise<{ w: number, h: number }> {
  ready().catch(() => {});   // often there before the frame is
  let image: ImageBitmap;
  try { image = await createImageBitmap(blob, { colorSpaceConversion: "none" }); }
  catch { throw new Error("This browser can't open this photo. Try a JPEG or a PNG."); }
  try {
    if (Math.min(image.width, image.height) < 160) throw new Error("This photo is too small: its short side is under 160 pixels.");
    const f = Math.min(1, KEEP / Math.max(image.width, image.height));
    const w = Math.max(1, Math.round(image.width * f)), h = Math.max(1, Math.round(image.height * f));
    const c = new OffscreenCanvas(w, h).getContext("2d", { willReadFrequently: true })!;
    c.fillStyle = "#fff"; c.fillRect(0, 0, w, h);
    c.imageSmoothingQuality = "high"; c.drawImage(image, 0, 0, w, h);
    photo = c.getImageData(0, 0, w, h);
    return { w, h };
  } finally { image.close(); }
}

/** `asked` is when the question came: what passed since was spent getting ready. */
async function answer(r: Runner, p: Pixels, corners: Corner[] | null, asked: number): Promise<Answer> {
  const { recipe, ids, rule, threshold } = r.model, { batch, input } = recipe, m = ids.length, begun = performance.now();
  let last = begun, prepare = 0, look = 0;
  const lap = (): number => { const t = performance.now(), d = t - last; last = t; return d; };
  const v = view(p, corners, recipe.longest), squares = boxes(v.width, v.height, recipe), logits = new Float32Array(squares.length * m);
  step("look", 0, squares.length);
  for (let i = 0; i < squares.length; i += batch) {
    if (photo !== p) throw new Error("Another photo was opened.");
    const some = squares.slice(i, i + batch), x = new Float32Array(batch * 3 * input * input);   // a short batch is filled with black
    cut(v, some, input, x);
    prepare += lap();
    logits.set((await r.run(x)).subarray(0, some.length * m), i * m);
    look += lap();
    step("look", i + some.length, squares.length);
  }
  const score = vote(logits, squares.length, rule[1]);
  return { matches: best(score, ids, 20), sure: score.reduce((a, b) => Math.max(a, b), 0) >= threshold,
    crop: new ImageData(v.data, v.width, v.height), pieces: squares.length, engine: r.engine,
    ms: { ready: begun - asked, prepare, look } };
}

/** Looks at the photo. If the engine fails halfway, as when a phone takes its graphics chip back from a page it had put
 * aside, everything is started again, once. */
async function find(p: Pixels | null, corners: Corner[] | null): Promise<Answer> {
  if (!p) throw new Error("There is no photo open.");
  const asked = performance.now(), first = await ready();
  try { return await answer(first, p, corners, asked); } catch (e) {
    if (photo !== p) throw e;
    loading = null;
    await first.close().catch(() => {});
    return answer(await ready(), p, corners, asked);
  }
}

/** One search at a time: an engine can't run two. */
let turn: Promise<unknown> = Promise.resolve();
function inTurn<T>(f: () => Promise<T>): Promise<T> {
  const mine = turn.then(f);
  turn = mine.catch(() => {});
  return mine;
}

onmessage = async ({ data }: MessageEvent<Ask>) => {
  if ("root" in data) { ({ root, engines } = data); return; }
  if ("load" in data) return allow();
  try {
    const now = photo;   // the one this question is about
    reply({ n: data.n, value: "open" in data ? await open(data.open) : await inTurn(() => find(now, data.find)) });
  } catch (e) { reply({ n: data.n, error: e instanceof Error ? e.message : String(e) }); }
};
