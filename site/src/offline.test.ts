import { gzipSync } from "node:zlib";
import { afterEach, expect, test, vi } from "vitest";
import { keepRest, take } from "./offline";

afterEach(() => { vi.unstubAllGlobals(); vi.unstubAllEnvs(); });

test("one pattern is taken out of the pack", async () => {
  const a = gzipSync('{"id":"a"}'), b = gzipSync('{"id":"data5/J09A"}'), pack = new Blob([a, b]);
  const where: Record<string, [number, number]> = { a: [0, a.length], data5__J09A: [a.length, b.length] };
  expect(await take(pack, where, "data5__J09A")).toEqual({ id: "data5/J09A" });
  expect(await take(pack, where, "nothing")).toBeNull();
});
test("the network waits for the service worker, but not after a hard reload, which passes it over", async () => {
  vi.stubEnv("PROD", true);
  for (const [active, first] of [[null, "waits"], [{}, "goes on"]] as const) {
    let charge = () => {};
    vi.stubGlobal("navigator", { serviceWorker: { controller: null, register: async () => ({ active }),
      addEventListener: (_: string, f: () => void) => { charge = f; } } });
    vi.resetModules();
    const on = (await import("./offline")).ready().then(() => "goes on");
    expect(await Promise.race([on, new Promise(done => setTimeout(done, 50, "waits"))])).toBe(first);
    charge();
    expect(await on).toBe("goes on");
  }
});
test("what the service worker came too late to keep is asked for again, and nothing else", async () => {
  const kept = ["ort/ort.webgpu.min.mjs", "library/patterns.json"], asked: string[] = [];   // a first photo on a slow connection
  vi.stubGlobal("caches", { match: async (path: string) => kept.includes(path) ? new Response("{}") : undefined });
  vi.stubGlobal("fetch", async (path: string) => { asked.push(path); return new Response('{"file":"khatem-1.bin"}'); });
  await keepRest();
  expect(asked).toEqual(["model/model.json", "model/khatem-1.bin", "ort/runtime.bin", "ort/ort-wasm-simd-threaded.asyncify.mjs",
    "library/patterns.bin", "library/index.json", "library/map.json"]);
});
