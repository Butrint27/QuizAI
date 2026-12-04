import { afterEach, expect, it, vi } from "vitest";
import {
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
} from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router-dom";
import { AuthPage } from "./AuthPage";
import { api } from "../../api/client";
const signIn = vi.fn();
vi.mock("./context", () => ({
  useAuth: () => ({ user: null, loading: false, error: null, signIn }),
}));
vi.mock("../../api/client", () => ({ api: vi.fn() }));
afterEach(() => {
  cleanup();
  vi.clearAllMocks();
});
function mount(kind?: "student" | "teacher") {
  render(
    <QueryClientProvider
      client={
        new QueryClient({ defaultOptions: { queries: { retry: false } } })
      }
    >
      <MemoryRouter>
        <AuthPage registration={kind} />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}
it("provides separate website teacher/student registration", () => {
  mount();
  expect(
    screen
      .getByRole("link", { name: "Join as a teacher" })
      .getAttribute("href"),
  ).toBe("/register/teacher");
  expect(screen.getByRole("link", { name: "Join as a student" })).toBeTruthy();
});
it("shows a real empty classroom catalogue instead of hardcoded options", async () => {
  vi.mocked(api).mockResolvedValue([]);
  mount("student");
  expect(
    await screen.findByText(
      "No classrooms are available yet. Ask your teacher to create one.",
    ),
  ).toBeTruthy();
  expect(
    (screen.getByLabelText("Classroom") as HTMLSelectElement).disabled,
  ).toBe(true);
});
it("does not render an API failure as an empty classroom catalogue", async () => {
  vi.mocked(api).mockRejectedValue(new Error("Database unavailable"));
  mount("student");
  expect(await screen.findByRole("alert")).toHaveProperty(
    "textContent",
    expect.stringContaining("Database unavailable"),
  );
  expect(
    screen.queryByText(
      "No classrooms are available yet. Ask your teacher to create one.",
    ),
  ).toBeNull();
});
it("submits login through the centralized authentication provider", async () => {
  signIn.mockResolvedValue(undefined);
  mount();
  fireEvent.change(screen.getByLabelText("Email"), {
    target: { value: "fictional@example.com" },
  });
  fireEvent.change(screen.getByLabelText("Password"), {
    target: { value: "test password" },
  });
  fireEvent.click(screen.getByRole("button", { name: "Sign in" }));
  await waitFor(() =>
    expect(signIn).toHaveBeenCalledWith(
      "fictional@example.com",
      "test password",
    ),
  );
});
