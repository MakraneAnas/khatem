import { expect, test } from "vitest";
import { arrive, route } from "./router";

test("routes", () => {
  expect(["", "#/", "#/nowhere", "#/browse", "#/photo", "#/matches", "#/saved", "#/how"].map(h => route(h).page))
    .toEqual(["home", "home", "home", "browse", "photo", "matches", "saved", "how"]);
  expect(route("#/p/data5/J09A")).toEqual({ page: "pattern", id: "data5/J09A" });
});
test("a page without its photo leads back", () => {
  expect(arrive({ page: "photo" }, false, false)).toEqual({ page: "home" });
  expect(arrive({ page: "matches" }, false, false)).toEqual({ page: "home" });
  expect(arrive({ page: "matches" }, true, false)).toEqual({ page: "photo" });
  expect(arrive({ page: "matches" }, true, true)).toEqual({ page: "matches" });
  expect(arrive({ page: "browse" }, false, false)).toEqual({ page: "browse" });
});
