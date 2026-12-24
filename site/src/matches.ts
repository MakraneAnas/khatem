/** The matches page: the closest drawings beside the part of the wall that was framed, or "Not sure". */
import { svg, view } from "./draw";
import { PATTERNS, esc, percent, photoCredit } from "./html";
import { keepAll } from "./offline";
import { loadPattern } from "./pattern";
import { REFUSED, add } from "./saved";
import type { Answer } from "./recognise";
import { patternHash } from "./router";
import type { Sample, Shot } from "./shot";
import type { Match } from "./vote";

const STEP = 5;   // drawings shown at first, and added each time

export const verdict = (a: Answer): { title: string, text: string } => a.sure
  ? { title: "The closest patterns", text: "Compare them with your wall, and open the one that matches." }
  : { title: "Not sure", text: "No drawing stands out, so this pattern may not be in the library. These are the closest, in case one is right." };

/** Where the pattern of a sample's label comes among the matches, from 1; 0 when it doesn't. */
const rank = (s: Sample, m: Match[]): number => m.findIndex(x => s.patterns.includes(x.id)) + 1;

/** What a sample's label says about the answer, with this many matches shown. */
export function truth(s: Sample, m: Match[], shown: number): string {
  if (s.patterns.length === 0) return `This pattern isn't in the library, so "Not sure" is the right answer.`;
  const n = rank(s, m);
  if (n === 1) return "The right pattern is the first one.";
  if (n === 0) return "Khatem gets this one wrong. The right pattern isn't in its first twenty.";
  return `${n <= shown ? "Khatem's first answer is wrong here." : "Khatem gets this one wrong."} The right pattern is number ${n}.`;
}

const card = (m: Match): string => `<a href="${esc(patternHash(m.id))}"><span class="drawn" aria-hidden="true"></span>
  <span class="title">${esc(m.id)}</span>
  <span class="share"><span class="bar"><span style="width: ${m.share * 100}%"></span></span>${percent(m.share)} of the votes</span></a>`;

/** The drawing and its title, in a card already on the page. */
async function fill(li: HTMLElement, m: Match): Promise<void> {
  const drawn = li.querySelector<HTMLElement>(".drawn")!;
  try {
    const p = await loadPattern(m.id), { box, cell } = view(p, { w: 600, h: 600, across: 2.5, tiles: 4000 });
    drawn.innerHTML = svg(p, box, cell); li.querySelector(".title")!.textContent = p.title;
  } catch (e) { drawn.textContent = e instanceof Error ? e.message : String(e); drawn.removeAttribute("aria-hidden"); }
}

/** Once what was just added is on the screen. A hidden page never paints, so it doesn't wait for long. */
const painted = (): Promise<void> => new Promise(done => { requestAnimationFrame(() => setTimeout(done)); setTimeout(done, 300); });

export function matchesPage(root: HTMLElement, mine: Shot): void {
  const a = mine.answer!, { title, text } = verdict(a), { sample } = mine;
  const label = sample && mine.corners === sample.corners ? sample : null;   // it's about the frame the sample came with
  root.innerHTML = `
    <h1 tabindex="-1">${title}</h1>
    <p class="dim">${text}</p>
    ${label ? `<p class="truth"></p>` : ""}
    <div class="found">
      <figure class="yours">
        <div class="band"><canvas role="img" aria-label="The part you framed, straightened" width="${a.crop.width}" height="${a.crop.height}"></canvas></div>
        ${sample ? `<figcaption>Photo: ${photoCredit(sample)}, straightened here.</figcaption>` : ""}
      </figure>
      <ol class="cards"><li class="more"><button type="button">Show more</button></li></ol>
    </div>
    <details class="nothing"><summary>None of these</summary>
      <p>It may be a pattern the library doesn't have. You can <a href="#/photo">move the corners and try again</a>, or
        <a href="#/browse">look through all ${PATTERNS}</a>.</p>
      <form class="keep">
        <p>Or keep this wall, to look into it later: the part you framed, the date and the five closest patterns. It stays in this browser
          until you export it or delete it.</p>
        <label>Where is it? (optional) <input name="place" maxlength="200" autocomplete="off"></label>
        <button>Save this wall</button>
        <p class="said" role="status"></p>
      </form></details>
    <p class="print"></p>`;
  root.querySelector("canvas")!.getContext("2d")!.putImageData(a.crop, 0, 0);
  const list = root.querySelector(".cards")!, last = root.querySelector<HTMLElement>(".more")!;
  let shown = 0;

  const more = async (): Promise<void> => {
    const cards = a.matches.slice(shown, shown + STEP).map(m => {
      const li = document.createElement("li");
      li.innerHTML = card(m); list.insertBefore(li, last);
      return { li, m };
    });
    if (shown > 0) cards[0].li.querySelector("a")!.focus({ preventScroll: true });   // the button goes away in the end
    shown += cards.length;
    last.hidden = shown >= a.matches.length;
    if (label) {
      const n = rank(label, a.matches), id = label.patterns[0];
      root.querySelector(".truth")!.innerHTML = esc(truth(label, a.matches, shown)) + (id && (n === 0 || n > shown)
        ? ` <a href="${esc(patternHash(n ? a.matches[n - 1].id : id))}">See the right pattern</a>` : "");
    }
    await Promise.all(cards.map(c => fill(c.li, c.m)));
  };
  last.querySelector("button")!.addEventListener("click", () => void more());

  const keep = root.querySelector<HTMLFormElement>(".keep")!, said = keep.querySelector<HTMLElement>(".said")!, save = keep.querySelector("button")!;
  keep.addEventListener("submit", async e => {
    e.preventDefault();
    save.disabled = true; said.className = "said"; said.textContent = "Saving…";
    try {
      const photo = await new Promise<Blob>((done, fail) => root.querySelector("canvas")!.toBlob(b => b ? done(b) : fail(new Error(REFUSED)), "image/jpeg", .9));
      const place = keep.querySelector("input")!, credit = sample && (({ place, author, licence, licence_url, page }) => ({ place, author, licence, licence_url, page }))(sample);
      await add({ date: new Date().toISOString(), place: place.value.trim(), photo, sure: a.sure, matches: a.matches.slice(0, 5), credit });
      place.disabled = true; save.textContent = "Saved"; said.innerHTML = `It's in this browser. <a href="#/saved">See your saved walls</a>`;
    } catch (err) { save.disabled = false; said.className = "said error"; said.textContent = err instanceof Error ? err.message : String(err); }
  });

  void more().then(painted).then(() => {
    mine.ms = performance.now() - mine.asked;
    const s = (ms: number): string => `${(ms / 1000).toFixed(1)} s`, wait = a.ms.ready >= 500 ? a.ms.ready : 0;
    root.querySelector(".print")!.textContent = `${a.pieces} pieces, ${s(mine.ms - wait)} on the ` +
      `${a.engine === "webgpu" ? "graphics chip" : "processor"}${wait ? `, after ${s(wait)} to get ready` : ""}. ` +
      "A share of the votes is not a chance of being right.";
    keepAll();
  });
}
