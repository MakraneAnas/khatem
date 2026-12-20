/** Recognition, as the pages use it. The work is done in a worker, so the page stays smooth and the photo stays here. */
import type { Engine } from "./engine";
import { NOT_LOADED } from "./files";
import type { Corner } from "./frame";
import type { Match } from "./vote";

export type { Engine };
/** The first twenty matches, whether the best is above the "not sure" threshold, the frame straightened, how many pieces
 * were looked at, and the milliseconds to wait for the network, to prepare the pieces and to look at them. */
export type Answer = { matches: Match[], sure: boolean, crop: ImageData, pieces: number, engine: Engine,
  ms: { ready: number, prepare: number, look: number } };
export type Step = { stage: "fetch" | "look", done: number, total: number };   // bytes, or pieces
/** What the page sends the worker, and what comes back. */
export type Ask = { root: string, engines: Engine[] } | { load: true } | { n: number, open: Blob } | { n: number, find: Corner[] | null };
export type Reply = { step: Step } | { n: number, value: unknown } | { n: number, error: string };

/** One worker for the whole visit, so the network is loaded once. */
export class Recogniser {
  onstep: (s: Step) => void = () => {};
  private worker: Worker | null = null;
  private waiting = new Map<number, { yes: (v: any) => void, no: (e: Error) => void }>();
  private n = 0;

  /** `root` is the folder that holds ort/ and model/, the page's own by default. `engines` are tried in that order. The
   * network isn't fetched before `keeper` is there: what comes earlier might have to come again. */
  constructor(private root = new URL(".", document.baseURI).href, private engines: Engine[] = ["webgpu", "wasm"],
    private keeper: Promise<unknown> = Promise.resolve()) {
    this.start();
  }

  /** The upright photo's size, as it is kept. Also starts fetching the network. */
  open(photo: Blob): Promise<{ w: number, h: number }> { return this.ask({ n: ++this.n, open: photo }); }

  /** The patterns closest to this frame of the last photo opened, or to the whole photo. */
  find(corners: Corner[] | null): Promise<Answer> { return this.ask({ n: ++this.n, find: corners }); }

  private ask<T>(a: Ask & { n: number }): Promise<T> {
    const worker = this.worker ?? this.start();
    return new Promise((yes, no) => { this.waiting.set(a.n, { yes, no }); worker.postMessage(a); });
  }

  private start(): Worker {
    const worker = new Worker(new URL("./recognise.worker.ts", import.meta.url), { type: "module" });
    worker.onmessage = ({ data }: MessageEvent<Reply>) => {
      if ("step" in data) return this.onstep(data.step);
      const w = this.waiting.get(data.n);
      this.waiting.delete(data.n);
      if ("error" in data) w?.no(new Error(data.error)); else w?.yes(data.value);
    };
    worker.onerror = () => {   // its script didn't come, or it died: the next call starts another
      this.worker = null;
      worker.terminate();
      for (const w of this.waiting.values()) w.no(new Error(NOT_LOADED));
      this.waiting.clear();
    };
    worker.postMessage({ root: this.root, engines: this.engines } satisfies Ask);
    void this.keeper.then(() => worker.postMessage({ load: true } satisfies Ask));
    return this.worker = worker;
  }
}
