import { afterEach, expect, it, vi } from "vitest";
import { getStatus } from "./api";
afterEach(() => vi.unstubAllGlobals());
it("reports a failed health response rather than presenting connected services", async () => {
  vi.stubGlobal("fetch", vi.fn().mockResolvedValue({ ok: false }));
  await expect(getStatus()).rejects.toThrow(
    "The backend could not report service status.",
  );
});
