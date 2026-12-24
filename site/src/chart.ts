/** A dot and its interval on each row of a table. The numbers stand beside the marks, so nothing has to be hovered, and a
 * screen reader reads the same table without the drawing. */
import { esc } from "./html";

export type Row = { name: string, value: number, lo: number, hi: number, main?: boolean, note?: string };
export type Scale = { min: number, max: number, ticks: number[], tick: (v: number) => string, text: (v: number) => string };

/** `groups` are the rows under their titles ("" for none). `heads` name the first and the last column. */
export function intervals(groups: [string, Row[]][], s: Scale, caption: string, heads: [string, string]): string {
  const at = (v: number): number => Math.round(Math.min(1, Math.max(0, (v - s.min) / (s.max - s.min))) * 1000) / 10;
  const lines = s.ticks.map(t => `<i${t === 0 && s.min < 0 ? ` class="zero"` : ""} style="left:${at(t)}%"></i>`).join("");
  const small = (t?: string): string => t ? ` <small>${esc(t)}</small>` : "";
  const row = (r: Row): string => `<tr${r.main ? ` class="main"` : ""}><th scope="row">${esc(r.name)}${small(r.note)}</th>
    <td class="plot" aria-hidden="true">${lines}<span class="reach" style="left:${at(r.lo)}%;right:${100 - at(r.hi)}%"></span><span class="at" style="left:${at(r.value)}%"></span></td>
    <td>${esc(s.text(r.value))}${small(`${s.text(r.lo)} to ${s.text(r.hi)}`)}</td></tr>`;
  return `<table class="forest"><caption>${esc(caption)}</caption>
    <thead><tr><th scope="col">${esc(heads[0])}</th><td></td><th scope="col">${esc(heads[1])}</th></tr></thead>
    ${groups.map(([title, rows]) => `<tbody>${title ? `<tr class="group"><th scope="rowgroup" colspan="3">${esc(title)}</th></tr>` : ""}${rows.map(row).join("")}</tbody>`).join("")}
    <tfoot aria-hidden="true"><tr><td></td><td class="scale">${s.ticks.map(t => `<span style="left:${at(t)}%">${esc(s.tick(t))}</span>`).join("")}</td><td></td></tr></tfoot></table>`;
}
