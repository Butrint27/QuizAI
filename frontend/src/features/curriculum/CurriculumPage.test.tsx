import { afterEach, expect, it, vi } from "vitest";
import { cleanup, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router-dom";
import { CurriculumPage } from "./CurriculumPage";
import { request } from "../../lib/client";
vi.mock("../../lib/client", () => ({ request: vi.fn() }));
vi.mock("../academics/hooks", () => ({
  useAcademics: () => ({
    context: {
      data: {
        assignments: [{ id: "a", class_id: "class", subject_id: "history" }],
      },
      error: null,
    },
    classes: { data: [{ id: "class", name: "A1" }] },
    subjects: { data: [{ id: "history", name: "History" }] },
  }),
}));
afterEach(() => {
  cleanup();
  vi.clearAllMocks();
});
it("resets the topic form only after refreshed positions are available", async () => {
  const topics: { id: string; title: string; position: number }[] = [];
  vi.mocked(request).mockImplementation(async (_path, method, body) => {
    if (method === "POST") {
      const data = body as { title: string; position: number };
      topics.push({ id: `t${topics.length}`, ...data });
      return { id: topics.at(-1)?.id };
    }
    return {
      chapters: [
        {
          id: "chapter",
          title: "World War II",
          position: 0,
          description: null,
          topics: structuredClone(topics),
        },
      ],
      progress: [],
    };
  });
  render(
    <QueryClientProvider
      client={
        new QueryClient({ defaultOptions: { queries: { retry: false } } })
      }
    >
      <MemoryRouter>
        <CurriculumPage />
      </MemoryRouter>
    </QueryClientProvider>,
  );
  const input = await screen.findByLabelText("New learning topic");
  const form = input.closest("form")!;
  const user = userEvent.setup();
  await user.type(input, "The invasion of Poland");
  await user.click(screen.getByRole("button", { name: "Add topic" }));
  await waitFor(() => expect((input as HTMLInputElement).value).toBe(""));
  expect(
    (form.querySelector('[name="position"]') as HTMLInputElement).value,
  ).toBe("1");
  await user.type(input, "The end of World War II");
  await user.click(screen.getByRole("button", { name: "Add topic" }));
  await waitFor(() => expect(topics).toHaveLength(2));
  expect(topics.map((t) => t.position)).toEqual([0, 1]);
});
