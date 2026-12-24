/** "How well it works": the final score beside the baseline's, what is behind it, every wall it missed, and its limits.
 * The numbers and the pictures come from khatem.results. */
import { intervals, type Row, type Scale } from "./chart";
import { NOT_LOADED } from "./files";
import { CODE, CREDIT, LIBRARY, LICENCE, PATTERNS, count, esc, fileName, photoCredit } from "./html";
import { patternHash } from "./router";
import type { Credit } from "./shot";

const FOLDER = "results/";
const FIRST = ["1", "5", "20"] as const;

type Share = { hits: number, n: number };
type Part = { n: number, five: number };
type Score = Record<typeof FIRST[number], Share & { rate: number, lo: number, hi: number }>;
export type Results = {
  at: string, n: number, photos: number, buildings: number, scores: [Score, Score],   // Khatem's, then the baseline's
  gap: { diff: number, lo: number, hi: number, only_a: number, only_b: number }, earlier: { at: string } & Record<typeof FIRST[number], number>,
  where: (Part & { building: string })[], recorded: { there: Part, elsewhere: Part }, not_sure: { library: Share, other: Share },
  effects: { effect: string, diff: number, lo: number, hi: number, five: number }[],
  noise: { n: number, diff: number, lo: number, hi: number }, full_five: number,
  speed: { phone: string, photos: number, median: number, slowest: number },
  pairs: { pattern: string, photo: string, fakes: string[], credit: Credit }[],
  misses: { photo: string, credit: Credit, patterns: string[], rank: number, guess: string }[],
};

const EFFECTS: Record<string, string> = { blur: "Blur and noise", joints: "Joints between tiles", perspective: "A slanted view", stains: "Stains",
  light: "Uneven light", relief: "Relief", edge: "Another pattern beside it", colour: "Camera colours", shadow: "Shadows" };

const whole = (v: number): string => `${Math.round(v * 100)}%`;
const day = (d: string): string => new Date(`${d}T12:00Z`).toLocaleDateString("en-GB", { day: "numeric", month: "long", year: "numeric", timeZone: "UTC" });

/** 63 -> "63rd". */
export const nth = (n: number): string => count(n) + (n % 100 >= 11 && n % 100 <= 13 ? "th" : ["th", "st", "nd", "rd"][n % 10] ?? "th");

/** -.357 -> "−0.36", .007 -> "+0.01". */
export const signed = (v: number): string => (v < 0 ? "−" : v > 0 ? "+" : "") + Math.abs(v).toFixed(2);

const SHARES: Scale = { min: 0, max: 1, ticks: [0, .5, 1], tick: whole, text: whole };
const CHANGES: Scale = { min: -.6, max: .3, ticks: [-.6, -.3, 0, .3], tick: v => signed(v).replace(/0$|\.00$/, ""), text: signed };

const img = (file: string, side: number, alt = ""): string => `<img src="${esc(file)}" alt="${esc(alt)}" width="${side}" height="${side}" loading="lazy" decoding="async">`;

function scores(r: Results): string {
  const titles = { 1: "The right pattern comes first", 5: "It's in the first five", 20: "It's in the first twenty" };
  return intervals(FIRST.map((k): [string, Row[]] => [titles[k], r.scores.map((s, i) => ({ name: ["Khatem", "DINOv2"][i], value: s[k].rate, lo: s[k].lo, hi: s[k].hi,
    main: i === 0, note: `${s[k].hits} of ${s[k].n}` }))]), SHARES, "How often the right pattern is found", ["Model", "Share"]);
}

function effects(r: Results): string {
  const clear = (e: { lo: number, hi: number }): boolean => e.lo > 0 || e.hi < 0;
  return intervals([["", r.effects.map(e => ({ name: EFFECTS[e.effect] ?? e.effect, value: e.diff, lo: e.lo, hi: e.hi, main: clear(e), note: clear(e) ? "clear" : "could be chance" }))],
    ["For comparison", [{ name: "The same recipe, trained twice", value: r.noise.diff, lo: r.noise.lo, hi: r.noise.hi }]]],
    CHANGES, "What the score loses without each effect", ["Left out", "Change"]);
}

const pair = (p: Results["pairs"][number]): string => `<li>${img(FOLDER + p.photo, 320, `Tiles at ${p.credit.place}`)}${p.fakes.map(f => img(FOLDER + f, 160)).join("")}</li>`;

const drawing = (id: string, name: string): string => `<a href="${esc(patternHash(id))}">${img(`${LIBRARY}thumbs/${fileName(id)}.webp`, 192)}<span>${name}</span></a>`;

const miss = (m: Results["misses"][number]): string => `<li class="miss"><img src="${esc(FOLDER + m.photo)}" alt="The wall Khatem missed" loading="lazy" decoding="async">
  <h3>${esc(m.credit.place)}</h3><p>The right pattern came ${nth(m.rank)}.</p>
  <div class="two">${drawing(m.patterns[0], "The right pattern")}${drawing(m.guess, "Khatem's first answer")}</div>
  <p class="print">Photo: ${photoCredit(m.credit)}</p></li>`;

export function page(r: Results): string {
  const [khatem, baseline] = r.scores, five = khatem["5"], theirs = baseline["5"], { there, elsewhere } = r.recorded, blur = r.effects.find(e => e.effect === "blur");
  return `
    <h1 tabindex="-1">How well it works</h1>
    <div class="hero"><strong>${whole(five.rate)}</strong>
      <p>On ${r.n} tiled walls that Khatem had never seen, the right pattern was in its first five answers for ${five.hits}.
        DINOv2, a general image model used as it comes, manages ${theirs.hits} (${whole(theirs.rate)}).</p></div>
    <p class="dim">Measured once, on ${day(r.at)}, with the app as it is here, and nothing was tuned afterwards. The walls are in ${r.photos} openly licensed photos
      of ${r.buildings} buildings.</p>

    <h2>The score</h2>
    ${scores(r)}
    <p>Each line is a 95% interval: where the score would probably fall with photos of other buildings of this kind. The lines are long because
      photos of one building are alike, and ${r.buildings} buildings are few.</p>
    <p>Khatem finds ${r.gap.only_a} walls that DINOv2 misses, and ${r.gap.only_b === 0 ? "misses none that DINOv2 finds" : `misses ${r.gap.only_b} that DINOv2 finds`}.
      These walls were scored once before, on ${day(r.earlier.at)}: on a computer, where it looks at more pieces of each photo, the same network
      found ${r.earlier["5"]}. The app looks at fewer, to be fast: on a ${esc(r.speed.phone)}, half of its answers came within ${r.speed.median} seconds and the
      slowest took ${r.speed.slowest}.</p>
    <details><summary>Building by building</summary>
      <table class="plain"><thead><tr><th scope="col">Building</th><th scope="col">Walls</th><th scope="col">In the first five</th></tr></thead>
        <tbody>${r.where.map(w => `<tr><th scope="row">${esc(w.building)}</th><td>${w.n}</td><td>${w.five}</td></tr>`).join("")}</tbody></table></details>

    <h2>When it isn't sure</h2>
    <p>If no pattern gets enough of the votes, Khatem says "Not sure", and shows the closest ones all the same. It said so for ${r.not_sure.other.hits} of
      ${r.not_sure.other.n} photos that show no pattern of the library, which is what it should do. It also said so for ${r.not_sure.library.hits} of
      ${r.not_sure.library.n} that do show one.</p>

    <h2>Real walls and fake photos</h2>
    <p>There were no labelled photos of these ${PATTERNS} patterns to learn from, so Khatem learned them from fake ones only. They are made from the catalogue's drawings, with new
      colours, joints, light, stains, blur and angles each time. On the left is a piece of a real wall. The three beside it are fakes of the same pattern, chosen to
      show how much they vary.</p>
    <ul class="pairs"><li class="names"><span>Real</span><span>Fake</span></li>${r.pairs.map(pair).join("")}</ul>

    <h2>What each effect is worth</h2>
    <p>Nine more networks were trained, each with one effect left out, and scored on ${r.noise.n} real photos kept for tuning. A photo counts 1 when the right
      pattern comes first, 1/2 when it comes second, 1/3 when third, and so on. The score is the average.</p>
    ${effects(r)}
    <p>${blur ? `Only blur is clearly worth it: without it, the right pattern is in the first five for ${blur.five} photos instead of ${r.full_five}. ` : ""}For
      the others, ${r.noise.n} photos are too few to tell.</p>

    <h2>The ${r.misses.length} walls it missed</h2>
    <p>All of them, the nearest miss first.</p>
    <ul class="misses">${r.misses.map(miss).join("")}</ul>

    <h2>What the score doesn't say</h2>
    <ul class="limits">
      <li>Walls elsewhere are harder. For ${there.n} of the ${r.n}, the catalogue recorded the pattern in the photo's own building, so its drawing may come from the same
        wall. Khatem finds ${there.five} of ${there.n} there, and ${elsewhere.five} of the other ${elsewhere.n}.</li>
      <li>One person labelled the photos by hand and kept only the patterns they were sure of. Walls that are hard to recognise are missing from the test.</li>
      <li>DINOv2's suggestions helped to find the labels, and Khatem's own answers never did. If that favours one of them, it's DINOv2.</li>
      <li>This is about tiles. Khatem reads carved stone, wood and plaster badly.</li>
      <li>A pattern the catalogue doesn't have can't be found, and the catalogue doesn't have them all.</li>
    </ul>

    <h2>How it's made</h2>
    <ol class="limits">
      <li>${PATTERNS} drawings of Mediterranean patterns come from the Tiling Database.</li>
      <li>A small network (ResNet-18), which already knew the everyday photos of ImageNet, learned to tell them apart in three hours on a laptop's graphics card,
        on fake photos made as it went.</li>
      <li>The app straightens the part of the wall you frame and cuts it into pieces of several sizes. The network compares each piece with the ${PATTERNS} patterns, and
        the pieces vote.</li>
      <li>All of it runs in your browser. No photo leaves your phone or computer.</li>
    </ol>
    <p><a href="${CODE}">The code, the labels and every score are on GitHub.</a></p>

    <h2>Credits</h2>
    <p>Drawings and records: ${esc(CREDIT.replace(", CC BY-NC-SA 2.0", ""))}. The fake photos are made from them and shared under the same licence,
      <a href="${LICENCE}" rel="license">CC BY-NC-SA 2.0</a>.</p>
    <p>The real photos are from Wikimedia Commons, cropped, straightened and made smaller here, and keep their own licences. Those beside the fakes:</p>
    <ul class="limits">${r.pairs.map(p => `<li>${photoCredit(p.credit)}</li>`).join("")}</ul>`;
}

export async function howPage(root: HTMLElement): Promise<void> {
  const r = await fetch(FOLDER + "results.json").catch(() => { throw new Error(NOT_LOADED); });
  const all: Results | null = r.ok ? await r.json().catch(() => null) : null;
  if (!all) throw new Error("The results are missing. Build them with: python -m khatem.results");
  root.innerHTML = page(all);
}
