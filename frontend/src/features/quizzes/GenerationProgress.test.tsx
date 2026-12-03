import { expect, it, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { GenerationProgress } from "./GenerationProgress";
it("reports actual persisted counts and lets the teacher resume a failed batch", async () => {
  const resume = vi.fn(),
    user = userEvent.setup();
  const { unmount } = render(
    <GenerationProgress
      job={{
        id: "job",
        status: "failed",
        retry_count: 1,
        failure_code: "generation_failed",
        completed_questions: 3,
        requested_questions: 10,
        last_batch_error: "ollama_timeout",
      }}
      busy={false}
      onRetry={resume}
    />,
  );
  expect(
    screen.getByText("3 of 10 questions validated and saved."),
  ).toBeTruthy();
  expect((screen.getByRole("progressbar") as HTMLProgressElement).value).toBe(
    3,
  );
  await user.click(
    screen.getByRole("button", { name: "Resume saved generation" }),
  );
  expect(resume).toHaveBeenCalledWith("job");
  unmount();
});
