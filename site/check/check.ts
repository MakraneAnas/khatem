/** Development only: the validation photos through the app's own code in a real browser, against Python's answers
 * (runs/phone/check.json), with the time each photo takes. Add ?engine=wasm to leave the graphics chip out. */
import type { Corner } from "../src/frame";
import { Recogniser, type Answer, type Engine } from "../src/recognise";

type Item = { id: string, file: string, corners: Corner[] | null, patterns: string[], five: string[], score: number, sure: boolean };
type Run = { a: Answer, size: string, opened: number, found: number };

const el = <T extends HTMLElement>(id: string) => document.getElementById(id) as T;
const files = new URL("../check-files/", location.href).href, only = new URLSearchParams(location.search).get("engine");
const r = new Recogniser(new URL("../", location.href).href, only ? [only as Engine] : undefined);
const ms = (v: number): string => `${Math.round(v)} ms`;
const median = (v: number[]): number => { const s = [...v].sort((a, b) => a - b), k = s.length >> 1; return s.length % 2 ? s[k] : (s[k - 1] + s[k]) / 2; };
const say = (text: string): void => { el("out").append(text + "\n"); };

async function photo(file: string): Promise<Blob> {
  const a = await fetch(files + file);
  if (!a.ok) throw new Error(`${file}: ${a.status}`);
  return a.blob();
}

async function look(b: Blob, corners: Corner[] | null): Promise<Run> {
  const t = performance.now(), { w, h } = await r.open(b), u = performance.now(), a = await r.find(corners);
  return { a, size: `${w} x ${h}`, opened: u - t, found: performance.now() - u };
}

/** Numbers only, to runs/phone/reports.jsonl on the laptop, so nobody has to type what a phone measured. */
async function report(what: object): Promise<void> {
  const gpu = await (navigator as any).gpu?.requestAdapter().catch(() => null);
  const { vendor, architecture, description } = gpu?.info ?? {};
  const about = { at: new Date().toISOString(), agent: navigator.userAgent, cores: navigator.hardwareConcurrency, isolated: crossOriginIsolated,
    gpu: gpu ? [vendor, architecture, description].filter(Boolean).join(" ") : null };
  await fetch(files + "report", { method: "POST", body: JSON.stringify({ ...about, ...what }) }).catch(() => {});
}

async function all(): Promise<void> {
  const { items }: { items: Item[] } = await (await photo("phone/check.json")).text().then(JSON.parse);
  const start = performance.now();
  await look(await photo(items[0].file), items[0].corners);   // waits for the network: not counted below
  const loading = performance.now() - start, rows: (Run & { item: Item, first: boolean, five: boolean, sure: boolean, hit: boolean })[] = [];
  for (const item of items) {
    const run = await look(await photo(item.file), item.corners), five = run.a.matches.slice(0, 5).map(m => m.id);
    const row = { ...run, item, first: five[0] === item.five[0], five: item.five.every(p => five.includes(p)),
      sure: run.a.sure === item.sure, hit: item.patterns.some(p => five.includes(p)) };
    rows.push(row);
    if (!row.first || !row.five || !row.sure) {
      say(`${item.id}${row.first ? "" : " | another first"}${row.five ? "" : " | another five"}${row.sure ? "" : ` | ${run.a.sure ? "sure" : "not sure"} here`}` +
        `\n  Python ${item.five.join(", ")} (score ${item.score.toFixed(4)})\n  here   ${five.join(", ")}`);
    }
    el("now").textContent = `${rows.length} of ${items.length}`;
  }
  const count = (f: (w: typeof rows[0]) => boolean) => rows.filter(f).length, known = rows.filter(w => w.item.patterns.length && w.item.id !== "turned");
  const batches = (a: Answer) => Math.ceil(a.pieces / 16), engines = [...new Set(rows.map(w => w.a.engine))].join(" and ");
  const sum = {
    photos: rows.length, first: count(w => w.first), five: count(w => w.five), sure: count(w => w.sure),
    hits: known.filter(w => w.hit).length, known: known.length, engine: engines,
    photo: median(rows.map(w => w.found)), slowest: Math.max(...rows.map(w => w.found)), opened: median(rows.map(w => w.opened)),
    prepare: median(rows.map(w => w.a.ms.prepare)), batch: median(rows.map(w => w.a.ms.look / batches(w.a))),
    pieces: median(rows.map(w => w.a.pieces)), loading,
  };
  el("now").textContent = `Of ${sum.photos}: the same first ${sum.first}, the same five ${sum.five}, the same "not sure" ${sum.sure}. ` +
    `The pattern in the first five: ${sum.hits} of ${sum.known}. Engine: ${sum.engine}. A photo: ${ms(sum.photo)}, at most ${ms(sum.slowest)} ` +
    `(opening it ${ms(sum.opened)} more; preparing ${ms(sum.prepare)}, 16 pieces ${ms(sum.batch)}). The first answer, loading included: ${(loading / 1000).toFixed(1)} s.`;
  await report({ ...sum, rows: rows.map(w => ({ id: w.item.id, size: w.size, found: Math.round(w.found), first: w.first, five: w.five, sure: w.sure })) });
}

el<HTMLInputElement>("own").addEventListener("change", async e => {
  const b = (e.target as HTMLInputElement).files?.[0];
  if (!b) return;
  el("mine").textContent = "Looking…";
  try {
    const { a, size, opened, found } = await look(b, [[.15, .15], [.85, .15], [.85, .85], [.15, .85]]);
    el("mine").textContent = `${size}, ${(b.size / 1e6).toFixed(1)} MB: opened in ${ms(opened)}, answered in ${ms(found)} (${a.engine}, ${a.pieces} pieces). ` +
      `First: ${a.matches[0].id}, ${Math.round(a.matches[0].share * 100)}% of the votes, ${a.sure ? "sure" : "not sure"}. The middle of it, upright:`;
    const c = el<HTMLCanvasElement>("crop");
    c.width = a.crop.width; c.height = a.crop.height; c.getContext("2d")!.putImageData(a.crop, 0, 0);
    await report({ own: size, megabytes: b.size / 1e6, opened, found, engine: a.engine, pieces: a.pieces });
  } catch (err) { el("mine").textContent = (err as Error).message; }
});

all().catch(e => { el("now").textContent = `Stopped: ${(e as Error).message}`; })
  .finally(() => { el<HTMLInputElement>("own").disabled = false; });   // one photo at a time
