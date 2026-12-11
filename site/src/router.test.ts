import { expect, test } from "vitest";
import { route } from "./router";

test("routes", () => {
  expect(route("")).toEqual({ page: "browse" });
  expect(route("#/p/data5/J09A")).toEqual({ page: "pattern", id: "data5/J09A" });
});
