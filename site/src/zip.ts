/** Several files in one, as a .zip that any computer opens. Nothing is made smaller: the photos are JPEG already. */

const TABLE = Uint32Array.from({ length: 256 }, (_, n) => { for (let k = 0; k < 8; k++) n = n & 1 ? 0xedb88320 ^ n >>> 1 : n >>> 1; return n; });

export function crc32(data: Uint8Array): number {
  let c = 0xffffffff;
  for (const b of data) c = TABLE[(c ^ b) & 255] ^ c >>> 8;
  return (c ^ 0xffffffff) >>> 0;
}

const two = (n: number): number[] => [n & 255, n >>> 8 & 255], four = (n: number): number[] => [...two(n), ...two(n >>> 16)];

/** `at` is the time the files get, in the clock of whoever makes it. */
export function zip(files: { name: string, data: Uint8Array }[], at = new Date()): Uint8Array<ArrayBuffer> {
  const time = at.getHours() << 11 | at.getMinutes() << 5 | at.getSeconds() >> 1, day = at.getFullYear() - 1980 << 9 | at.getMonth() + 1 << 5 | at.getDate();
  const body: Uint8Array[] = [], list: Uint8Array[] = [], length = (some: Uint8Array[]): number => some.reduce((n, b) => n + b.length, 0);
  for (const { name, data } of files) {
    const called = new TextEncoder().encode(name);
    // The version that can open it, names in UTF-8, bytes as they are, when, the check sum, and the sizes
    const same = [...two(20), ...two(0x800), ...two(0), ...two(time), ...two(day), ...four(crc32(data)), ...four(data.length), ...four(data.length), ...two(called.length), ...two(0)];
    list.push(Uint8Array.from([...four(0x02014b50), ...two(20), ...same, ...two(0), ...two(0), ...two(0), ...four(0), ...four(length(body))]), called);
    body.push(Uint8Array.from([...four(0x04034b50), ...same]), called, data);
  }
  const end = Uint8Array.from([...four(0x06054b50), ...two(0), ...two(0), ...two(files.length), ...two(files.length), ...four(length(list)), ...four(length(body)), ...two(0)]);
  const all = [...body, ...list, end], out = new Uint8Array(length(all));
  all.reduce((n, b) => { out.set(b, n); return n + b.length; }, 0);
  return out;
}
