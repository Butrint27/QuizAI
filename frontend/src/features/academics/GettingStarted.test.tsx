import { afterEach, expect, it, vi } from "vitest";
import { cleanup, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { GettingStarted } from "./GettingStarted";
import { useManagement } from "./management";
vi.mock("./management", () => ({ useManagement: vi.fn() }));
afterEach(cleanup);
it("gives a new teacher graphical setup links rather than CLI instructions", () => {
  vi.mocked(useManagement).mockReturnValue({
    data: {
      setup: {
        years: false,
        semesters: false,
        classes: false,
        subjects: false,
        assignments: false,
        curriculum: false,
        quiz: false,
      },
    },
    error: null,
  } as ReturnType<typeof useManagement>);
  render(
    <MemoryRouter>
      <GettingStarted />
    </MemoryRouter>,
  );
  expect(
    screen
      .getByRole("link", { name: "Configure an academic year" })
      .getAttribute("href"),
  ).toBe("/academics/years");
  expect(
    screen
      .getByRole("link", { name: "Create a teaching assignment" })
      .getAttribute("href"),
  ).toBe("/academics/assignments");
  expect(screen.getAllByText("Next step")).toHaveLength(7);
});
it("uses saved setup state and hides the checklist only after every step is complete", () => {
  vi.mocked(useManagement).mockReturnValue({
    data: {
      setup: {
        years: true,
        semesters: true,
        classes: true,
        subjects: true,
        assignments: true,
        curriculum: true,
        quiz: true,
      },
    },
    error: null,
  } as ReturnType<typeof useManagement>);
  render(
    <MemoryRouter>
      <GettingStarted />
    </MemoryRouter>,
  );
  expect(screen.queryByRole("region", { name: "Getting started" })).toBeNull();
  expect(screen.getByRole("link", { name: "Create class" })).toBeTruthy();
});
