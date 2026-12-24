import { afterEach, expect, test, vi } from "vitest";
import { CREDIT } from "./html";
import { REFUSED, add, bundle, type Item } from "./saved";

const credit = { place: "Bahia Palace", author: "Someone", licence: "CC BY 4.0", licence_url: "https://creativecommons.org/licenses/by/4.0/", page: "https://commons.wikimedia.org/wiki/File:X.jpg" };
const item = (o: Partial<Item> = {}): Item => ({ id: 7, date: "2026-12-24T10:30:00.000Z", place: "", photo: new Blob([new Uint8Array([1, 2, 3])], { type: "image/jpeg" }), sure: false,
  matches: [{ id: "data5/J09A", share: .2512 }, { id: "data0/RD1", share: .1 }], credit: null, ...o });

afterEach(() => { vi.unstubAllGlobals(); });

test("an export holds each photo, and what goes with it", async () => {
  const files = await bundle([item({ place: "Fès" }), item({ id: 9, credit })], new Date("2026-12-24T11:00:00Z"));
  expect(files.map(f => f.name)).toEqual(["saved.json", "photos/2026-12-24-7.jpg", "photos/2026-12-24-9.jpg"]);
  expect([...files[1].data]).toEqual([1, 2, 3]);
  const { exported, patterns, walls } = JSON.parse(new TextDecoder().decode(files[0].data));
  expect([exported, patterns]).toEqual(["2026-12-24T11:00:00.000Z", CREDIT]);
  expect(walls[0]).toEqual({ photo: "photos/2026-12-24-7.jpg", date: "2026-12-24T10:30:00.000Z", place: "Fès", sure: false, credit: null,
    closest: [{ pattern: "data5/J09A", votes: .251, page: "https://tilingsearch.mit.edu/HTML/data5/J09A.html" }, { pattern: "data0/RD1", votes: .1, page: "https://tilingsearch.mit.edu/HTML/data0/RD1.html" }] });
  expect(walls[1]).toMatchObject({ place: null, credit });   // a sample's photo keeps its author
});
test("a browser that won't save says so", async () => {
  vi.stubGlobal("indexedDB", undefined);
  await expect(add(item())).rejects.toThrow(REFUSED);
  vi.stubGlobal("indexedDB", { open() { const r: { onerror?: () => void } = {}; setTimeout(() => r.onerror?.()); return r; } });
  await expect(add(item())).rejects.toThrow(REFUSED);
  expect(REFUSED).toBe("This browser won't let Khatem save here. A private window or a full phone does that.");
});
