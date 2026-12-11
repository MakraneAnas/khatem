/** Pages live in the address's hash, so the site needs no server. */

export type Route = { page: "browse" } | { page: "pattern", id: string };

/** "#/p/<id>" is a pattern page; anything else is browse. */
export function route(hash: string): Route {
  const m = /^#\/p\/(.+)$/.exec(hash);
  if (!m) return { page: "browse" };
  try { return { page: "pattern", id: decodeURIComponent(m[1]) }; } catch { return { page: "pattern", id: m[1] }; }
}

/** Ids are like "data5/J09A": safe in a hash as they are. */
export const patternHash = (id: string): string => "#/p/" + id;
