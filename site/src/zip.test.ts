import { expect, test } from "vitest";
import { crc32, zip } from "./zip";

const text = (s: string): Uint8Array => new TextEncoder().encode(s);

test("the check sum is the usual one", () => { expect(crc32(text("123456789"))).toBe(0xcbf43926); expect(crc32(text(""))).toBe(0); });
test("the directory lists every file, and its bytes are where it says", () => {
  const files = [{ name: "saved.json", data: text("{}") }, { name: "photos/Fès, médersa.jpg", data: new Uint8Array([255, 216, 0, 1, 2]) }, { name: "empty", data: new Uint8Array() }];
  const out = zip(files, new Date(2026, 11, 24, 18, 30, 8)), v = new DataView(out.buffer), end = out.length - 22;
  expect(v.getUint32(end, true)).toBe(0x06054b50);
  expect([v.getUint16(end + 8, true), v.getUint16(end + 10, true)]).toEqual([3, 3]);
  let at = v.getUint32(end + 16, true);
  expect(at + v.getUint32(end + 12, true)).toBe(end);
  for (const f of files) {
    expect(v.getUint32(at, true)).toBe(0x02014b50);
    const [flags, how, time, day] = [8, 10, 12, 14].map(k => v.getUint16(at + k, true)), length = v.getUint16(at + 28, true), local = v.getUint32(at + 42, true);
    expect([flags & 0x800, how]).toEqual([0x800, 0]);                                            // its name is UTF-8, its bytes as they are
    expect([time >> 11, time >> 5 & 63, 2 * (time & 31), (day >> 9) + 1980, day >> 5 & 15, day & 31]).toEqual([18, 30, 8, 2026, 12, 24]);
    expect(new TextDecoder().decode(out.subarray(at + 46, at + 46 + length))).toBe(f.name);
    expect([v.getUint32(at + 16, true), v.getUint32(at + 20, true), v.getUint32(at + 24, true)]).toEqual([crc32(f.data), f.data.length, f.data.length]);
    expect(v.getUint32(local, true)).toBe(0x04034b50);
    const start = local + 30 + v.getUint16(local + 26, true) + v.getUint16(local + 28, true);
    expect([...out.subarray(start, start + f.data.length)]).toEqual([...f.data]);
    at += 46 + length;
  }
});
