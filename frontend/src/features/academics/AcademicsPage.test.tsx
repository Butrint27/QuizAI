import { afterEach, expect, it, vi } from "vitest";
import {
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
} from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { AcademicsPage } from "./AcademicsPage";
import { request } from "../../lib/client";
import type { Management } from "./management";
vi.mock("../../lib/client", () => ({ request: vi.fn() }));
vi.mock("../../context/auth", () => ({
  useAuth: () => ({
    user: {
      id: "teacher",
      first_name: "Development",
      last_name: "Teacher",
      role: "teacher",
    },
  }),
}));
afterEach(() => {
  cleanup();
  vi.clearAllMocks();
});
function initial(): Management {
  return {
    years: [],
    semesters: [],
    classes: [],
    subjects: [],
    assignments: [],
    counts: {
      years: 0,
      semesters: 0,
      classes: 0,
      subjects: 0,
      assignments: 0,
      chapters: 0,
      topics: 0,
      quizzes: 0,
    },
    setup: {
      years: false,
      semesters: false,
      classes: false,
      subjects: false,
      assignments: false,
      curriculum: false,
      quiz: false,
    },
  };
}
function mount(section: string, data: Management, failFirst = false) {
  let failed = false;
  vi.mocked(request).mockImplementation(async (path, method, body) => {
    if (path === "/academics/management") {
      if (failFirst && !failed) {
        failed = true;
        throw new Error("Not Found");
      }
      return structuredClone(data);
    }
    if (method === "POST") {
      const record = { ...(body as object), id: "created", can_edit: true };
      data[section as "years"].push(record as Management["years"][number]);
      return record;
    }
    return [];
  });
  render(
    <QueryClientProvider
      client={
        new QueryClient({
          defaultOptions: {
            queries: { retry: false },
            mutations: { retry: false },
          },
        })
      }
    >
      <MemoryRouter initialEntries={[`/academics/${section}`]}>
        <Routes>
          <Route path="/academics/:section" element={<AcademicsPage />} />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  );
}
it("creates an academic year through the API and refreshes its saved table", async () => {
  mount("years", initial());
  const user = userEvent.setup();
  await screen.findByRole("form", { name: "Create academic year" });
  await user.type(screen.getByLabelText("Name"), "2026–2027");
  fireEvent.change(screen.getByLabelText("Start date"), {
    target: { value: "2026-09-01" },
  });
  fireEvent.change(screen.getByLabelText("End date"), {
    target: { value: "2027-06-30" },
  });
  await user.click(
    screen.getByRole("button", { name: "Create academic year" }),
  );
  await waitFor(() =>
    expect(request).toHaveBeenCalledWith("/academics/years", "POST", {
      name: "2026–2027",
      starts_on: "2026-09-01",
      ends_on: "2027-06-30",
      is_active: true,
    }),
  );
  expect(await screen.findByRole("cell", { name: "2026–2027" })).toBeTruthy();
});
it("rejects reversed dates before sending a write", async () => {
  mount("years", initial());
  await screen.findByRole("form", { name: "Create academic year" });
  fireEvent.change(screen.getByLabelText("Name"), {
    target: { value: "Bad dates" },
  });
  fireEvent.change(screen.getByLabelText("Start date"), {
    target: { value: "2027-09-01" },
  });
  fireEvent.change(screen.getByLabelText("End date"), {
    target: { value: "2026-09-01" },
  });
  fireEvent.submit(screen.getByRole("form", { name: "Create academic year" }));
  expect(await screen.findByRole("alert")).toHaveProperty(
    "textContent",
    "End date must follow start date.",
  );
  expect(
    vi.mocked(request).mock.calls.some(([, method]) => method === "POST"),
  ).toBe(false);
});
it("guides a new teacher to missing assignment prerequisites", async () => {
  mount("assignments", initial());
  expect(
    await screen.findByRole("link", { name: "Create an academic year" }),
  ).toHaveProperty("href", expect.stringContaining("/academics/years"));
  expect(
    screen.queryByRole("form", { name: "Create teaching assignment" }),
  ).toBeNull();
});
it("filters and resets semester/class dropdowns when the academic year changes", async () => {
  const data = initial();
  data.years = [
    { id: "y1", name: "Year one", is_active: true, can_edit: true },
    { id: "y2", name: "Year two", is_active: true, can_edit: true },
  ];
  data.semesters = [
    {
      id: "s1",
      name: "First year term",
      academic_year_id: "y1",
      is_active: true,
      can_edit: true,
    },
    {
      id: "s2",
      name: "Second year term",
      academic_year_id: "y2",
      is_active: true,
      can_edit: true,
    },
  ];
  data.classes = [
    {
      id: "c1",
      name: "A1",
      academic_year_id: "y1",
      is_active: true,
      can_edit: true,
    },
    {
      id: "c2",
      name: "B1",
      academic_year_id: "y2",
      is_active: true,
      can_edit: true,
    },
  ];
  data.subjects = [
    { id: "history", name: "History", is_active: true, can_edit: true },
  ];
  mount("assignments", data);
  const user = userEvent.setup();
  await screen.findByRole("form", { name: "Create teaching assignment" });
  expect(screen.queryByRole("option", { name: "Second year term" })).toBeNull();
  await user.selectOptions(screen.getByLabelText("Academic year"), "y2");
  expect(screen.queryByRole("option", { name: "First year term" })).toBeNull();
  await user.selectOptions(screen.getByLabelText("Semester"), "s2");
  await user.selectOptions(screen.getByLabelText("Class"), "c2");
  await user.selectOptions(screen.getByLabelText("Subject"), "history");
  await user.click(
    screen.getByRole("button", { name: "Create teaching assignment" }),
  );
  await waitFor(() =>
    expect(request).toHaveBeenCalledWith("/academics/assignments", "POST", {
      academic_year_id: "y2",
      semester_id: "s2",
      class_id: "c2",
      subject_id: "history",
      is_active: true,
    }),
  );
});

it("keeps the selected section truthful on API failure and retries its real data", async () => {
  mount("years", initial(), true);
  expect(await screen.findByRole("alert")).toHaveProperty(
    "textContent",
    "Could not load academic management data. Not Found",
  );
  expect(
    screen.queryByText(/Select an academic management section/),
  ).toBeNull();
  expect(screen.queryByRole("form")).toBeNull();
  await userEvent.click(
    screen.getByRole("button", { name: "Retry academic data" }),
  );
  expect(
    await screen.findByRole("form", { name: "Create academic year" }),
  ).toBeTruthy();
  expect(screen.queryByRole("alert")).toBeNull();
});
