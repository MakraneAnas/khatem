import { gzipSync } from "node:zlib";
import { afterEach, expect, test, vi } from "vitest";
import { grab, unpack, whole } from "./files";

const text = new TextEncoder().encode("pattern ".repeat(500)), packed = new Uint8Array(gzipSync(text));
afterEach(() => vi.unstubAllGlobals());

test("a gzipped file is opened, and a plain one left as it is", async () => {
  expect(await unpack(packed)).toEqual(text);
  expect(await unpack(text)).toEqual(text);
});
test("a file cut short is refused", async () => {
  await expect(unpack(packed.slice(0, -9))).rejects.toThrow();
});
test("a file tells how much of it has come, and a missing one is an error", async () => {
  vi.stubGlobal("fetch", async (url: string) => url === "there"
    ? new Response(packed, { headers: { "Content-Length": String(packed.length) } }) : new Response("no", { status: 404 }));
  const steps: [number, number][] = [];
  expect(await grab("there", (n, total) => steps.push([n, total]))).toEqual(packed);
  expect(steps[0]).toEqual([0, packed.length]);
  expect(steps.at(-1)).toEqual([packed.length, packed.length]);
  await expect(grab("gone", () => {})).rejects.toThrow("404");
});
test("a file that comes damaged is fetched once more, past every cache", async () => {
  const come = [packed.slice(0, -9), packed, packed.slice(0, -9), packed.slice(0, -9)], asked: unknown[] = [];
  vi.stubGlobal("fetch", async (_: string, o?: RequestInit) => { asked.push(o?.cache); return new Response(come[asked.length - 1]); });
  expect(await whole("it", () => {}, unpack)).toEqual(text);
  expect(asked).toEqual(["default", "reload"]);
  await expect(whole("it", () => {}, unpack)).rejects.toThrow();   // twice is enough: the person can try again
  expect(asked.length).toBe(4);
});
test("a file that doesn't come isn't asked for twice", async () => {
  let asked = 0;
  vi.stubGlobal("fetch", async () => { asked++; throw new TypeError("no signal"); });
  await expect(whole("it", () => {}, unpack)).rejects.toThrow("no signal");
  expect(asked).toBe(1);
});
