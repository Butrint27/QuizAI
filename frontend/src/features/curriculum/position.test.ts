import { expect, it } from "vitest";
import { nextPosition } from "./position";
it.each([
  [[], 0],
  [[{ position: 0 }, { position: 1 }], 2],
  [[{ position: 0 }, { position: 4 }], 5],
] as const)(
  "chooses an unused position after existing curriculum",
  (rows, expected) => {
    expect(nextPosition([...rows])).toBe(expected);
  },
);
