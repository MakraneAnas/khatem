import { afterEach, expect, test, vi } from "vitest";
import { NOT_LOADED } from "./files";
import { Recogniser, type Ask, type Reply } from "./recognise";

afterEach(() => vi.unstubAllGlobals());

test("a photo opens and a question is put at once; only the network waits for what will keep it", async () => {
  const told: string[] = [], fetched: string[] = [];
  vi.stubGlobal("fetch", async (url: string) => { fetched.push(url); throw new Error("no signal"); });
  vi.stubGlobal("createImageBitmap", async () => ({ width: 300, height: 200, close: () => {} }));
  vi.stubGlobal("OffscreenCanvas", class { getContext = () => ({ fillRect: () => {}, drawImage: () => {}, getImageData: () => ({}) }); });
  vi.stubGlobal("Worker", class {   // the real worker, on this thread
    onmessage: (e: { data: Reply }) => void = () => {};
    constructor() { vi.stubGlobal("postMessage", (data: Reply) => this.onmessage({ data })); }
    postMessage(data: Ask) { told.push(Object.keys(data).filter(k => k !== "n").join()); void (onmessage as Function)({ data }); }
  });
  vi.stubGlobal("onmessage", null);
  await import("./recognise.worker");
  let keeper = () => {};
  const r = new Recogniser("https://khatem.test/", ["wasm"], new Promise<void>(done => { keeper = done; }));
  expect(await r.open(new Blob())).toEqual({ w: 300, h: 200 });
  const answer = r.find(null);
  await new Promise(done => setTimeout(done, 20));
  expect([told, fetched]).toEqual([["root,engines", "open", "find"], []]);   // put later, it could be about another photo
  keeper();
  await expect(answer).rejects.toThrow(NOT_LOADED);
  expect(fetched).toEqual(["https://khatem.test/model/model.json"]);
});
