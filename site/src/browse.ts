/** The browse page: filters, the count, and the grid of thumbnails. */
import { facets, filterIndex, type Entry, type Filter } from "./data";
import { LIBRARY, count, esc } from "./html";
import { patternHash } from "./router";

const options = (values: [string | number, number][], name: (v: string | number) => string): string =>
  values.map(([v, n]) => `<option value="${esc(String(v))}">${esc(name(v))} (${count(n)})</option>`).join("");

export function browsePage(root: HTMLElement, all: Entry[]): void {
  const f = facets(all);
  root.innerHTML = `
    <form class="filters" role="search">
      <label>Region <select name="region"><option value="">All regions</option>${options(f.regions, String)}</select></label>
      <label>Star <select name="star"><option value="">Any star</option>${options(f.stars, v => `${v}-pointed`)}</select></label>
      <label>Symmetry <select name="symmetry"><option value="">Any symmetry</option>${options(f.symmetries, String)}</select></label>
      <label class="text">Search <input name="text" type="search" placeholder="Title or id" autocomplete="off"></label>
      <button type="reset">Clear</button>
    </form>
    <p class="count" aria-live="polite"></p>
    <ul class="grid">${all.map(e => `
      <li data-id="${esc(e.id)}"><a href="${esc(patternHash(e.id))}">
        <img src="${esc(LIBRARY + e.thumb)}" alt="" width="192" height="192" loading="lazy" decoding="async">
        <span>${esc(e.title)}</span></a></li>`).join("")}</ul>
    <p class="none" hidden>No pattern matches these filters.</p>`;

  const form = root.querySelector("form")!;
  const cards = [...root.querySelectorAll<HTMLLIElement>(".grid li")];
  const shownLine = root.querySelector<HTMLElement>(".count")!, none = root.querySelector<HTMLElement>(".none")!;

  const update = () => {
    const v = new FormData(form);
    const filter: Filter = {
      region: String(v.get("region") || "") || undefined,
      star: v.get("star") ? Number(v.get("star")) : undefined,
      symmetry: String(v.get("symmetry") || "") || undefined,
      text: String(v.get("text") || ""),
    };
    const keep = new Set(filterIndex(all, filter).map(e => e.id));
    for (const c of cards) c.hidden = !keep.has(c.dataset.id!);
    shownLine.textContent = `${count(keep.size)} of ${count(all.length)} patterns`;
    none.hidden = keep.size > 0;
  };
  form.addEventListener("submit", e => e.preventDefault());
  form.addEventListener("change", update);
  form.addEventListener("input", update);
  form.addEventListener("reset", () => setTimeout(update));
  update();
}
