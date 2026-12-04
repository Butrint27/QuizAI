import { afterEach, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { Workspace } from "./Workspace";
import { useAuth } from "../../context/auth";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { DashboardPage } from "../../features/dashboard/DashboardPage";
vi.mock("../../features/academics/management", () => ({
  useManagement: () => ({ data: undefined, error: null }),
}));
vi.mock("../../features/academics/hooks", () => ({
  useAcademics: () => ({
    context: { data: { enrollments: [] }, error: null },
    classes: { data: [] },
    subjects: { data: [] },
  }),
}));
vi.mock("../../lib/client", () => ({ request: vi.fn(async () => []) }));
vi.mock("../../context/auth", () => ({ useAuth: vi.fn() }));
afterEach(cleanup);
it("redirects unauthenticated visitors to sign in", () => {
  vi.mocked(useAuth).mockReturnValue({
    user: null,
    loading: false,
    error: "",
    signIn: vi.fn(),
    signOut: vi.fn(),
  });
  render(
    <MemoryRouter initialEntries={["/dashboard"]}>
      <Routes>
        <Route path="/dashboard" element={<Workspace />} />
        <Route path="/login" element={<p>Sign in required</p>} />
      </Routes>
    </MemoryRouter>,
  );
  expect(screen.getByText("Sign in required")).toBeTruthy();
});
it.each(["teacher", "student"] as const)(
  "keeps %s navigation and dashboard content without diagnostics",
  (role) => {
    vi.mocked(useAuth).mockReturnValue({
      user: {
        id: "user",
        first_name: "Test",
        last_name: "User",
        email: "test@example.com",
        role,
      },
      loading: false,
      error: "",
      signIn: vi.fn(),
      signOut: vi.fn(),
    });
    const { container } = render(
      <QueryClientProvider
        client={
          new QueryClient({ defaultOptions: { queries: { retry: false } } })
        }
      >
        <MemoryRouter initialEntries={["/dashboard"]}>
          <Routes>
            <Route element={<Workspace />}>
              <Route path="/dashboard" element={<DashboardPage />} />
            </Route>
          </Routes>
        </MemoryRouter>
      </QueryClientProvider>,
    );
    expect(screen.getByText("Welcome back, Test.")).toBeTruthy();
    expect(
      screen.getByText(role === "teacher" ? "Workspace classes" : "Classes"),
    ).toBeTruthy();
    const sidebar = container.querySelector("aside")!;
    const paths = [...sidebar.querySelectorAll("a")].map((link) =>
      link.getAttribute("href"),
    );
    expect(paths).toEqual(
      role === "teacher"
        ? [
            "/dashboard",
            "/dashboard",
            "/quizzes/new",
            "/curriculum",
            "/academics",
            "/quizzes",
            "/assessments/live",
            "/results",
            "/profile",
          ]
        : ["/dashboard", "/dashboard", "/results", "/profile"],
    );
    expect(
      sidebar.querySelector('a[aria-current="page"].nav')?.getAttribute("href"),
    ).toBe("/dashboard");
    expect(sidebar.querySelector('a[href="/system"]')).toBeNull();
    const toggle = screen.getByRole("button", { name: "Open navigation" });
    fireEvent.click(toggle);
    expect(toggle.getAttribute("aria-expanded")).toBe("true");
    const navigation = screen.getByRole("navigation", {
      name: "Main navigation",
    });
    expect(navigation.classList.contains("is-open")).toBe(true);
    fireEvent.keyDown(navigation, { key: "Escape" });
    expect(toggle.getAttribute("aria-expanded")).toBe("false");
    expect(document.activeElement).toBe(toggle);
    fireEvent.click(toggle);
    fireEvent.keyDown(toggle, { key: "Escape" });
    expect(toggle.getAttribute("aria-expanded")).toBe("false");
    fireEvent.click(toggle);
    fireEvent.click(sidebar.querySelector(".brand")!);
    expect(toggle.getAttribute("aria-expanded")).toBe("false");
  },
);
