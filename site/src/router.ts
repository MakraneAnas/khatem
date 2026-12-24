/** Pages live in the address's hash, so the site needs no server. */

type Own = "browse" | "photo" | "matches" | "saved" | "how";   // each at its own name
export type Route = { page: "home" | Own } | { page: "pattern", id: string };

/** "#/p/<id>" is a pattern page, "#/browse" and the like are themselves, and anything else is home. */
export function route(hash: string): Route {
  const p = /^#\/p\/(.+)$/.exec(hash);
  if (p) {
    try { return { page: "pattern", id: decodeURIComponent(p[1]) }; } catch { return { page: "pattern", id: p[1] }; }
  }
  const own = /^#\/(browse|photo|matches|saved|how)$/.exec(hash);
  return { page: own ? own[1] as Own : "home" };
}

/** Where a visit ends up. A reload forgets the photo, so its page leads home. Matches without an answer lead to the photo. */
export function arrive(r: Route, photo: boolean, answer: boolean): Route {
  const page = r.page === "matches" && !answer ? "photo" : r.page;
  if (page === "photo") return { page: photo ? "photo" : "home" };
  return r;
}

/** Ids are like "data5/J09A": safe in a hash as they are. */
export const patternHash = (id: string): string => "#/p/" + id;

export const hashOf = (r: Route): string => r.page === "pattern" ? patternHash(r.id) : r.page === "home" ? "#/" : "#/" + r.page;
