import "@testing-library/jest-dom/vitest";
import { afterEach, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { ScheduleForm } from "./ScheduleForm";
afterEach(cleanup);
const summary = {
  title: "History",
  classroom: "A1",
  subject: "History",
  questions: 3,
  points: "3",
  eligible: 2,
};
function mount() {
  const onConfirm = vi.fn();
  render(
    <ScheduleForm
      duration={20}
      timezone="Europe/Pristina"
      serverNow="2026-12-04T12:00:00Z"
      busy={false}
      summary={summary}
      onConfirm={onConfirm}
    />,
  );
  return onConfirm;
}
it("sends immediate mode without a client opening clock", () => {
  const submit = mount();
  fireEvent.click(screen.getByRole("button", { name: "Confirm publication" }));
  expect(submit).toHaveBeenCalledWith({
    schedule_mode: "immediate",
    duration_minutes: 20,
  });
});
it("explains incomplete scheduling and converts complete school time", () => {
  const submit = mount();
  fireEvent.click(screen.getByLabelText("Schedule for later"));
  expect(
    screen.getByRole("button", { name: "Confirm publication" }),
  ).toBeDisabled();
  expect(screen.getByText("Publication is disabled:")).toBeInTheDocument();
  fireEvent.change(screen.getByLabelText("Opening date"), {
    target: { value: "2026-12-05" },
  });
  fireEvent.change(screen.getByLabelText("Hour (00–23)"), {
    target: { value: "23" },
  });
  fireEvent.change(screen.getByLabelText("Minute (00–59)"), {
    target: { value: "55" },
  });
  expect(
    screen.getByRole("button", { name: "Confirm publication" }),
  ).toBeEnabled();
  fireEvent.click(screen.getByRole("button", { name: "Confirm publication" }));
  expect(submit).toHaveBeenCalledWith({
    schedule_mode: "scheduled",
    duration_minutes: 20,
    opens_at: "2026-12-05T22:55:00.000Z",
  });
});
it("rejects invalid durations before publishing", () => {
  mount();
  for (const value of ["0", "1.5", "1441", ""]) {
    fireEvent.change(screen.getByLabelText("Duration (minutes)"), {
      target: { value },
    });
    expect(
      screen.getByRole("button", { name: "Confirm publication" }),
    ).toBeDisabled();
  }
});
