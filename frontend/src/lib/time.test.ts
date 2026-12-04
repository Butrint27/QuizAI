import { describe, it, expect } from "vitest";
import { scheduledOpening } from "./time";
describe("school schedule conversion", () => {
  it("uses the requested Pristina label with the regional timezone rules", () => {
    expect(
      scheduledOpening(
        "2027-01-20",
        "23",
        "55",
        "Europe/Pristina",
      )?.toISOString(),
    ).toBe("2027-01-20T22:55:00.000Z");
  });
  it("rejects incomplete date and invalid hour", () => {
    expect(scheduledOpening("2027-01", "", "00", "Europe/Pristina")).toBeNull();
    expect(
      scheduledOpening("2027-01-20", "25", "00", "Europe/Pristina"),
    ).toBeNull();
  });
});
it("rejects nonexistent DST local time and invalid calendar dates", () => {
  expect(
    scheduledOpening("2027-03-28", "02", "30", "Europe/Pristina"),
  ).toBeNull();
  expect(
    scheduledOpening("2027-02-30", "12", "00", "Europe/Pristina"),
  ).toBeNull();
});
