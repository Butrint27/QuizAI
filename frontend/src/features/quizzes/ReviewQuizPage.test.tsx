import { afterEach, expect, it, vi } from "vitest";
import { cleanup, render, screen } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { ReviewQuizPage } from "./ReviewQuizPage";
import { request } from "../../lib/client";
vi.mock("../../lib/client", () => ({ request: vi.fn() }));
afterEach(() => {
  cleanup();
  vi.clearAllMocks();
});
it("explains why a draft with missing reviewed questions cannot publish", async () => {
  vi.mocked(request).mockImplementation(async (path) =>
    path === "/quizzes/quiz"
      ? {
          id: "quiz",
          title: "History",
          question_count: 1,
          max_points: "10",
          status: "under_review",
          published_at: null,
          questions: [],
          scope: [],
        }
      : [],
  );
  render(
    <QueryClientProvider
      client={
        new QueryClient({ defaultOptions: { queries: { retry: false } } })
      }
    >
      <MemoryRouter initialEntries={["/quizzes/quiz"]}>
        <Routes>
          <Route path="/quizzes/:id" element={<ReviewQuizPage />} />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  );
  expect(
    await screen.findByText(
      "Generate and review all 1 requested questions before publishing.",
    ),
  ).toBeTruthy();
  expect(
    (
      screen.getByRole("button", {
        name: "Publish assessment",
      }) as HTMLButtonElement
    ).disabled,
  ).toBe(true);
  expect(screen.getByText(/Scheduling timezone:/)).toBeTruthy();
});
