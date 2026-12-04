import { cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, it, vi } from "vitest";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router-dom";
import { DashboardPage } from "./DashboardPage";
import { request } from "../../lib/client";
vi.mock("../../lib/client", () => ({ request: vi.fn() }));
vi.mock("../../context/auth", () => ({
  useAuth: () => ({ user: { role: "teacher", first_name: "Development" } }),
}));
vi.mock("../academics/hooks", () => ({
  useAcademics: () => ({ context: {}, classes: {}, subjects: {} }),
}));
afterEach(() => {
  cleanup();
  vi.clearAllMocks();
});
it("reports unavailable statistics truthfully and recovers through retry without duplicate primary creation actions", async () => {
  let available = false;
  vi.mocked(request).mockImplementation(async (path) => {
    if (path === "/academics/management") {
      if (!available) throw new Error("Not Found");
      return { counts: { classes: 2, subjects: 3, quizzes: 0 }, setup: {} };
    }
    return [];
  });
  const { container } = render(
    <QueryClientProvider
      client={
        new QueryClient({ defaultOptions: { queries: { retry: false } } })
      }
    >
      <MemoryRouter>
        <DashboardPage />
      </MemoryRouter>
    </QueryClientProvider>,
  );
  expect(await screen.findByRole("alert")).toHaveProperty(
    "textContent",
    "Could not load workspace statistics. Not Found",
  );
  expect(screen.getAllByText("Unavailable")).toHaveLength(2);
  expect(
    container.querySelectorAll('a.primary[href="/quizzes/new"]'),
  ).toHaveLength(1);
  available = true;
  await userEvent.click(
    screen.getByRole("button", { name: "Retry workspace statistics" }),
  );
  expect(await screen.findByText("2", { selector: "strong" })).toBeTruthy();
  expect(screen.getByText("3", { selector: "strong" })).toBeTruthy();
  expect(screen.queryByRole("alert")).toBeNull();
});
