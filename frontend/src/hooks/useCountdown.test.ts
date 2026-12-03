import { expect, it } from "vitest";
import { remainingSeconds } from "./useCountdown";
it("uses server time and elapsed monotonic time rather than the browser clock", () => {
  expect(
    remainingSeconds("2027-01-01T10:10:00Z", "2027-01-01T10:00:00Z", 120000),
  ).toBe(480);
  expect(
    remainingSeconds("2027-01-01T10:10:00Z", "2027-01-01T10:00:00Z", 999999),
  ).toBe(0);
});
