/** Home: take a photo, choose one, or try a sample. */
import { NOT_LOADED } from "./files";
import { PATTERNS, esc, photoCredit } from "./html";
import type { Sample } from "./shot";

const FOLDER = "samples/";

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

/** `open` takes a photo to the frame page. When it can't, the page says why under its buttons. */
export function homePage(root: HTMLElement, open: (photo: Blob, sample: Sample | null) => Promise<void>): void {
  root.innerHTML = `
    <h1 tabindex="-1">Which pattern is this?</h1>
    <p class="lead">Photograph a geometric pattern on a tiled wall. Khatem looks for it among ${PATTERNS} patterns recorded
      around the Mediterranean. Your photo stays on your <span class="finger">phone</span><span class="mouse">computer</span>.</p>
    <p class="dim">It's made for tiles: it reads carved stone, wood and plaster badly.</p>
    <div class="choices">
      <button type="button" class="finger main" data-for="camera">Take a photo</button>
      <button type="button" class="main" data-for="file">Choose a photo</button>
      <a class="button" href="#/browse">Browse ${PATTERNS} patterns</a>
    </div>
    <input type="file" name="camera" accept="image/*" capture="environment" hidden>
    <input type="file" name="file" accept="image/*" hidden>
    <p class="said" role="status"></p>
    <h2>No wall nearby? Try one of these.</h2>
    <div class="tries"></div>`;
  const said = root.querySelector<HTMLElement>(".said")!;

  let busy = false;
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
