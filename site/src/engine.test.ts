import { expect, test } from "vitest";
import { firstGood } from "./engine";

const start = async (name: string) => {
  if (name === "broken") throw new Error("no adapter");
  return { name, answersWell: name !== "wrong" };
};
const good = async (e: { answersWell: boolean }) => e.answersWell;

test("an engine that can't start, or answers wrongly, is passed over", async () => {
  const dropped: string[] = [], drop = async (e: { name: string }) => { dropped.push(e.name); };
  expect((await firstGood(["broken", "wrong", "fine", "never tried"], start, good, drop))?.name).toBe("fine");
  expect(dropped).toEqual(["wrong"]);
});
test("with no good engine there is none", async () => {
  expect(await firstGood(["broken", "wrong"], start, good, async () => {})).toBeNull();
});
