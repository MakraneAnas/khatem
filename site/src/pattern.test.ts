import { afterEach, expect, test, vi } from "vitest";
import { NOT_LOADED } from "./files";
import { loadPattern } from "./pattern";

const answers = (r: () => Response): void => { vi.stubGlobal("fetch", async () => r()); };
afterEach(() => { vi.unstubAllGlobals(); });

test("a pattern the library doesn't have is told apart from a server in trouble", async () => {
  answers(() => new Response("{}", { status: 404 }));
  await expect(loadPattern("data5/NOPE")).rejects.toThrow("The library has no pattern with the id data5/NOPE.");
  answers(() => new Response("<!doctype html>"));   // some hosts answer any address with their own page
  await expect(loadPattern("data5/NOPE")).rejects.toThrow("The library has no pattern with the id data5/NOPE.");
  answers(() => new Response("busy", { status: 503 }));
  await expect(loadPattern("data5/J09A")).rejects.toThrow(NOT_LOADED);
});
test("without a connection, it says how to keep a drawing", async () => {
  answers(() => { throw new TypeError("Failed to fetch"); });
  await expect(loadPattern("data5/J09A")).rejects.toThrow("Open it once with a connection");
});
