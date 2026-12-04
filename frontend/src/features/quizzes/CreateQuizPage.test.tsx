import { afterEach, expect, it, vi } from "vitest";
import { cleanup, render, screen } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router-dom";
import { CreateQuizPage } from "./CreateQuizPage";
vi.mock("../academics/hooks", () => ({
  useAcademics: () => ({
    context: { data: { assignments: [] }, error: null },
    classes: { data: [] },
    subjects: { data: [] },
  }),
}));
afterEach(cleanup);
it("provides a graphical teaching-assignment action when quiz prerequisites are missing", () => {
  render(
    <QueryClientProvider client={new QueryClient()}>
      <MemoryRouter>
        <CreateQuizPage />
      </MemoryRouter>
    </QueryClientProvider>,
  );
  expect(
    screen
      .getByRole("link", { name: "Create teaching assignment" })
      .getAttribute("href"),
  ).toBe("/academics/assignments");
  expect(screen.queryByText(/import.*setup/i)).toBeNull();
});
