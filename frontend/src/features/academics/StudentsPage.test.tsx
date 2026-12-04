import { afterEach, expect, it, vi } from "vitest";
import { cleanup, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router-dom";
import { StudentsPage } from "./StudentsPage";
import { request } from "../../lib/client";
vi.mock("../../lib/client", () => ({ request: vi.fn() }));
vi.mock("./hooks", () => ({
  useAcademics: () => ({
    classes: {
      data: [
        { id: "c1", name: "A1", grade_level: 10 },
        { id: "c2", name: "A2", grade_level: 10 },
      ],
    },
    subjects: { data: [{ id: "history", name: "History" }] },
    context: { data: { assignments: [] }, error: null },
  }),
}));
afterEach(() => {
  cleanup();
  vi.clearAllMocks();
});
function mount() {
  const enrollment = {
    id: "enrollment",
    class_id: "c1",
    status: "pending",
    student: {
      id: "student",
      first_name: "Alex",
      last_name: "Development",
      email: "dev@example.com",
    },
  };
  vi.mocked(request).mockImplementation(async (_path, method) => {
    if (method === "POST") {
      enrollment.status = "approved";
      return {};
    }
    return { items: [structuredClone(enrollment)], has_more: false };
  });
  render(
    <QueryClientProvider
      client={
        new QueryClient({ defaultOptions: { queries: { retry: false } } })
      }
    >
      <MemoryRouter>
        <StudentsPage />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}
it("approves enrollment through the existing scoped API and refreshes the row", async () => {
  mount();
  const user = userEvent.setup();
  await user.click(await screen.findByRole("button", { name: "Approve" }));
  await waitFor(() =>
    expect(request).toHaveBeenCalledWith(
      "/academics/enrollments/enrollment/decision",
      "POST",
      { approve: true },
    ),
  );
  expect(await screen.findByText("approved")).toBeTruthy();
  expect(screen.queryByRole("button", { name: "Approve" })).toBeNull();
  expect(screen.queryByRole("button", { name: "Next students" })).toBeNull();
  expect(
    screen
      .getByRole("link", { name: "View academic performance" })
      .getAttribute("href"),
  ).toBe("/results?student_id=student");
});
it("passes the selected class and submitted name to server-side student search", async () => {
  mount();
  const user = userEvent.setup();
  await screen.findByText("Alex Development");
  await user.selectOptions(screen.getByLabelText("Class"), "c1");
  await user.type(screen.getByLabelText("Student name"), "Alex");
  await user.click(screen.getByRole("button", { name: "Search students" }));
  await waitFor(() =>
    expect(request).toHaveBeenCalledWith(
      "/academics/students?offset=0&q=Alex&class_id=c1",
    ),
  );
});
