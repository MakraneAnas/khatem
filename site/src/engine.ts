/** What runs the network: the graphics chip through WebGPU, or the processor through WebAssembly. */
export type Engine = "webgpu" | "wasm";

/** The first engine of the list that starts and answers the known images well, or null. One that starts and fails is
 * dropped before the next is tried. */
export async function firstGood<E, T>(engines: E[], start: (e: E) => Promise<T>, good: (t: T) => Promise<boolean>,
  drop: (t: T) => Promise<unknown>): Promise<T | null> {
  for (const e of engines) {
    let t: T | undefined;
    try {
      t = await start(e);
      if (await good(t)) return t;
    } catch { /* this one can't: try the next */ }
    if (t !== undefined) await drop(t).catch(() => {});
  }
  return null;
}
