/** Home: take a photo, choose one, or try a sample. */
import { svg, view } from "./draw";
import { NOT_LOADED } from "./files";
import { PATTERNS, esc, photoCredit } from "./html";
import { GLAZES, choose } from "./make";
import { loadPattern } from "./pattern";
import { patternHash } from "./router";
import type { Sample } from "./shot";

const FOLDER = "samples/";
/** The drawing beside the words on a wide screen: a colour for each of its groups, and for its background. */
const BESIDE = { id: "data18/SEV2", glazes: ["Cobalt", "Black", "Green", "Honey", "Turquoise"], ground: "White" };

async function loadSamples(): Promise<Sample[]> {
  const r = await fetch(FOLDER + "samples.json").catch(() => { throw new Error(NOT_LOADED); });
  const all = r.ok ? await r.json().catch(() => null) : null;
  if (!all) throw new Error("The sample photos are missing. Build them with: python -m khatem.phone samples");
  return all;
}

async function samplePhoto(s: Sample): Promise<Blob> {
  const r = await fetch(FOLDER + s.file).catch(() => null);
  if (!r?.ok) throw new Error(NOT_LOADED);
  return r.blob();
}

/** A link to the pattern's page, which opens in the same colours. */
async function beside(figure: HTMLElement): Promise<void> {
  const p = await loadPattern(BESIDE.id), glaze = (name: string): string => GLAZES.find(g => g[0] === name)![1];
  const groups = BESIDE.glazes.map(glaze), ground = glaze(BESIDE.ground), mine = { ...p, groups, ground };
  const { box, cell } = view(mine, { w: 600, h: 460, across: 1.6, tiles: 4000 });
  figure.innerHTML = `<a href="${esc(patternHash(p.id))}" aria-label="${esc(p.title)}">${svg(mine, box, cell)}</a><figcaption>${esc(p.title)}, in new colours</figcaption>`;
  figure.querySelector("a")!.addEventListener("click", () => { groups.forEach((c, g) => choose(p, g, c)); choose(p, "ground", ground); });
}

/** `open` takes a photo to the frame page. When it can't, the page says why under its buttons. */
export function homePage(root: HTMLElement, open: (photo: Blob, sample: Sample | null) => Promise<void>): void {
  root.innerHTML = `
    <div class="intro"><div>
    <h1 tabindex="-1">Which pattern is this?</h1>
    <p class="lead">Photograph a geometric pattern on a tiled wall. Khatem looks for it among ${PATTERNS} recorded around the
      Mediterranean, shows where else it's found, and gives you its drawing to recolour and export. Your photo stays on your
      <span class="finger">phone</span><span class="mouse">computer</span>.</p>
    <p class="dim">It's made for tiles: it reads carved stone, wood and plaster badly.</p>
    <div class="choices">
      <button type="button" class="finger main" data-for="camera">Take a photo</button>
      <button type="button" class="main" data-for="file">Choose a photo</button>
      <a class="button" href="#/browse">Browse ${PATTERNS} patterns</a>
    </div>
    <input type="file" name="camera" accept="image/*" capture="environment" hidden>
    <input type="file" name="file" accept="image/*" hidden>
    <p class="said" role="status"></p>
    </div><figure class="beside" hidden></figure></div>
    <h2>No wall nearby? Try one of these.</h2>
    <div class="tries"></div>`;
  const said = root.querySelector<HTMLElement>(".said")!;

  let busy = false;
  addEventListener("hashchange", () => { if (!busy) said.textContent = ""; });   // what was said is about the last try
  const take = async (photo: () => Blob | Promise<Blob>, sample: Sample | null) => {
    if (busy) return;
    busy = true; said.className = "said"; said.textContent = "Opening the photo…";
    try { await open(await photo(), sample); said.textContent = ""; } catch (e) {
      said.className = "said error"; said.textContent = e instanceof Error ? e.message : String(e);
      said.scrollIntoView({ block: "nearest" });   // a sample may be pressed far below
    } finally { busy = false; }
  };
  for (const input of root.querySelectorAll<HTMLInputElement>("input[type=file]")) {
    root.querySelector(`[data-for=${input.name}]`)!.addEventListener("click", () => { if (!busy) input.click(); });
    input.addEventListener("change", () => {
      const photo = input.files?.[0];
      input.value = "";   // or the same photo couldn't be chosen twice
      if (photo) void take(() => photo, null);
    });
  }

  const wide = matchMedia("(min-width: 900px)"), figure = root.querySelector<HTMLElement>(".beside")!;
  const draw = (): void => {
    if (!wide.matches) return;
    wide.removeEventListener("change", draw);
    beside(figure).then(() => { figure.hidden = false; }, () => {});   // without it, Home still works
  };
  wide.addEventListener("change", draw); draw();

  const tries = root.querySelector<HTMLElement>(".tries")!;
  loadSamples().then(all => {
    tries.innerHTML = `
      <ul class="samples">${all.map((s, i) => `<li><button type="button" data-n="${i}">
        <img src="${esc(FOLDER + s.thumb)}" alt="" width="320" height="320" decoding="async"><span>${esc(s.place)}</span></button></li>`).join("")}</ul>
      <p class="dim">Khatem gets one of them wrong. They helped to tune it, so they don't count in its score.</p>
      <details><summary>Photo credits</summary>
        <ul>${all.map(s => `<li>${photoCredit(s)}</li>`).join("")}</ul>
        <p>Each is shown smaller here, and as it is once you open it.</p></details>`;
    for (const b of tries.querySelectorAll<HTMLButtonElement>("button")) {
      const s = all[Number(b.dataset.n)], name = b.querySelector("span")!;
      b.addEventListener("click", async () => {
        if (busy) return;
        name.textContent = "Opening…";
        await take(() => samplePhoto(s), s);
        name.textContent = s.place;
      });
    }
  }).catch(e => { tries.innerHTML = `<p class="error">${esc(e instanceof Error ? e.message : String(e))}</p>`; });
}
