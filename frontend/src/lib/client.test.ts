import { afterEach, expect, it, vi } from "vitest";
import { request } from "./client";
afterEach(() => {
  vi.unstubAllGlobals();
  document.cookie = "quizai_csrf=; Max-Age=0; path=/";
});
it("uses cookie credentials and the session CSRF token for writes", async () => {
  document.cookie = "quizai_csrf=csrf-test-token; path=/";
  const fetch = vi.fn().mockResolvedValue({ ok: true, status: 204 });
  vi.stubGlobal("fetch", fetch);
  await request("/auth/logout", "POST");
  expect(fetch.mock.calls[0][1]).toEqual(
    expect.objectContaining({
      credentials: "include",
      method: "POST",
      headers: expect.objectContaining({ "X-CSRF-Token": "csrf-test-token" }),
    }),
  );
});
it("signals session expiry so authentication and cached private data can be cleared", async () => {
  const expired = vi.fn();
  window.addEventListener("quizai-session-expired", expired);
  vi.stubGlobal(
    "fetch",
    vi.fn().mockResolvedValue({
      ok: false,
      status: 401,
      json: async () => ({ detail: "Sign in again." }),
    }),
  );
  try {
    await expect(request("/auth/me")).rejects.toThrow("Sign in again.");
    expect(expired).toHaveBeenCalledOnce();
  } finally {
    window.removeEventListener("quizai-session-expired", expired);
  }
});

it("uses the approved frontend-to-backend port configuration", () => {
  expect(import.meta.env.VITE_API_BASE_URL).toBe(
    "http://localhost:8000/api/v1",
  );
});
