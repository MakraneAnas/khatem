/** Large files: fetched with their progress, and unzipped here, so any plain file server will do. */
export type Bytes = Uint8Array<ArrayBuffer>;
type Got = (bytes: number, total: number) => void;

/** What runs the network, as vite.config.ts lays it out: the .wasm, gzipped, and its two scripts. */
export const RUNTIME = { wasm: "ort/runtime.bin", api: "ort/ort.webgpu.min.mjs", threads: "ort/ort-wasm-simd-threaded.asyncify.mjs" };

export const NOT_LOADED = "Khatem couldn't finish loading. Check your connection and try again.";

/** Unzips a gzipped file, or gives a plain one back as it is. A file cut short is an error. */
export async function unpack(b: Bytes): Promise<Bytes> {
  if (b[0] !== 0x1f || b[1] !== 0x8b) return b;
  return new Uint8Array(await new Response(new Blob([b]).stream().pipeThrough(new DecompressionStream("gzip"))).arrayBuffer());
}

/** Fetches a file. `got` hears how many bytes have come, and how many the server announced (0 when it didn't), first
 * with none. An answer that isn't ok is an error. */
export async function grab(url: string, got: Got, cache: RequestCache = "default"): Promise<Bytes> {
  const r = await fetch(url, { cache });
  if (!r.ok || !r.body) throw new Error(`${url}: ${r.status}`);
  const total = Number(r.headers.get("Content-Length")) || 0, parts: Uint8Array[] = [], reader = r.body.getReader();
  let n = 0;
  got(0, total);
  for (;;) {
    const { done, value } = await reader.read();
    if (done) break;
    parts.push(value); n += value.length;
    got(n, total);
  }
  const all = new Uint8Array(n);
  let at = 0;
  for (const p of parts) { all.set(p, at); at += p.length; }
  return all;
}

/** Fetches a file and reads it. One that can't be read came damaged, and may have been kept like that: without fetching
 * it once more, past every cache, no later try would ever work. */
export async function whole<T>(url: string, got: Got, read: (b: Bytes) => T | Promise<T>): Promise<T> {
  const b = await grab(url, got);
  try { return await read(b); } catch { return read(await grab(url, got, "reload")); }
}
