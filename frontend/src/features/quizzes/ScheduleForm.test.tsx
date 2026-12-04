import {
  cleanup,
  fireEvent,
  render,
  screen,
  within,
} from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { ScheduleForm } from "./ScheduleForm";
import { durationMinutes, openingTime } from "./scheduling";
afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
});
it("publishes immediately without client timestamps", () => {
  const publish = vi.fn();
  render(<ScheduleForm busy={false} prerequisites={[]} onPublish={publish} />);
  fireEvent.click(screen.getByRole("button", { name: "Publish assessment" }));
  expect(publish).toHaveBeenCalledWith({
    schedule_mode: "immediate",
    duration_minutes: 20,
  });
  expect(screen.queryByLabelText("Opening date")).toBeNull();
});
it("validates incomplete later dates and invalid durations, and prevents form submission", () => {
  const publish = vi.fn();
  render(<ScheduleForm busy={false} prerequisites={[]} onPublish={publish} />);
  fireEvent.click(screen.getByLabelText("Schedule for later"));
  fireEvent.change(screen.getByLabelText("Duration (minutes)"), {
    target: { value: "1.5" },
  });
  expect(screen.getByText(/Enter a whole-number duration/)).toBeTruthy();
  fireEvent.submit(screen.getByRole("form"));
  expect(publish).not.toHaveBeenCalled();
});
it("uses minute-only 24-hour controls, handles midnight rollover and converts local input to UTC", () => {
  const publish = vi.fn();
  render(<ScheduleForm busy={false} prerequisites={[]} onPublish={publish} />);
  fireEvent.click(screen.getByLabelText("Schedule for later"));
  fireEvent.change(screen.getByLabelText("Opening date"), {
    target: { value: "2030-06-01" },
  });
  fireEvent.change(screen.getByLabelText("Hour (00–23)"), {
    target: { value: "23" },
  });
  fireEvent.change(screen.getByLabelText("Minute (00–59)"), {
    target: { value: "45" },
  });
  fireEvent.change(screen.getByLabelText("Duration preset"), {
    target: { value: "45" },
  });
  expect(
    within(
      screen.getByRole("region", { name: "Scheduling summary" }),
    ).getByText(/Closes: 02 Jun 2030,? 00:30/),
  ).toBeTruthy();
  fireEvent.click(screen.getByRole("button", { name: "Publish assessment" }));
  expect(publish).toHaveBeenCalledWith({
    schedule_mode: "scheduled",
    duration_minutes: 45,
    opens_at: new Date("2030-06-01T23:45:00").toISOString(),
  });
});
it("blocks past starts, approval prerequisites and concurrent saves with explanations", () => {
  render(
    <ScheduleForm
      busy={true}
      prerequisites={["Approve every question before publishing."]}
      onPublish={vi.fn()}
    />,
  );
  expect(
    screen.getByText("Approve every question before publishing."),
  ).toBeTruthy();
  expect(screen.getByText("Wait for the current save to finish.")).toBeTruthy();
  expect(
    (
      screen.getByRole("button", {
        name: "Publish assessment",
      }) as HTMLButtonElement
    ).disabled,
  ).toBe(true);
});
it("rejects impossible dates, times and non-integer or out-of-range durations", () => {
  expect(openingTime("2030-02-30", "10", "00")).toBeNull();
  expect(openingTime("2030-01-01", "24", "00")).toBeNull();
  expect(openingTime("2030-01-01", "10", "60")).toBeNull();
  expect(openingTime("2030-01", "10", "00")).toBeNull();
  for (const raw of ["", "0", "1441", "-1", "1.5", "1e2"])
    expect(durationMinutes(raw)).toBeNull();
});
it("rejects past opening dates", () => {
  render(<ScheduleForm busy={false} prerequisites={[]} onPublish={vi.fn()} />);
  fireEvent.click(screen.getByLabelText("Schedule for later"));
  for (const [label, value] of [
    ["Opening date", "2000-01-01"],
    ["Hour (00–23)", "10"],
    ["Minute (00–59)", "00"],
  ])
    fireEvent.change(screen.getByLabelText(label), { target: { value } });
  expect(
    screen.getByText("Choose an opening time in the future."),
  ).toBeTruthy();
});
