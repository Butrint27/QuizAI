import { afterEach, expect, it, vi } from "vitest";
import { cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { QuestionEditor } from "./QuestionEditor";
afterEach(cleanup);
const question = {
  id: "q",
  text: "Which year?",
  position: 0,
  explanation: "Explanation",
  difficulty: "easy",
  is_approved: false,
  options: [0, 1, 2, 3].map((i) => ({
    id: String(i),
    text: `Option ${i}`,
    position: i,
    is_correct: i === 2,
  })),
};
it("keeps published questions and options disabled", () => {
  const { unmount } = render(
    <QuestionEditor
      question={question}
      locked
      busy={false}
      onSave={vi.fn()}
      onRegenerate={vi.fn()}
      onDelete={vi.fn()}
      onMove={vi.fn()}
    />,
  );
  expect(
    (screen.getByLabelText("Question") as HTMLTextAreaElement).closest(
      "fieldset",
    )?.disabled,
  ).toBe(true);
  expect(screen.queryByRole("button", { name: "Save question" })).toBeNull();
  unmount();
});
it("sends teacher-reviewed approval and the selected correct option", async () => {
  const onSave = vi.fn(),
    user = userEvent.setup();
  render(
    <QuestionEditor
      question={question}
      locked={false}
      busy={false}
      onSave={onSave}
      onRegenerate={vi.fn()}
      onDelete={vi.fn()}
      onMove={vi.fn()}
    />,
  );
  await user.click(
    screen.getByLabelText("I reviewed and approve this question."),
  );
  await user.click(screen.getByRole("button", { name: "Save question" }));
  expect(onSave).toHaveBeenCalledWith(
    expect.objectContaining({ correct_answer_index: 2, is_approved: true }),
  );
});

it("submits a teacher-selected curriculum pair for an editable draft", async () => {
  const onSave = vi.fn(),
    user = userEvent.setup();
  const { unmount } = render(
    <QuestionEditor
      question={{ ...question, chapter_id: "c1", topic_id: "t1" }}
      scope={[
        {
          chapter_id: "c1",
          topic_id: "t1",
          chapter_title: "World War I",
          topic_title: "Alliances",
        },
        {
          chapter_id: "c2",
          topic_id: "t2",
          chapter_title: "World War II",
          topic_title: "Major events",
        },
      ]}
      locked={false}
      busy={false}
      onSave={onSave}
      onRegenerate={vi.fn()}
      onDelete={vi.fn()}
      onMove={vi.fn()}
    />,
  );
  await user.selectOptions(screen.getByLabelText("Chapter & topic"), "c2|t2");
  await user.click(screen.getByRole("button", { name: "Save question" }));
  expect(onSave).toHaveBeenCalledWith(
    expect.objectContaining({ chapter_id: "c2", topic_id: "t2" }),
  );
  unmount();
});

it("keeps long answer options editable as multiline text without changing the saved payload", async () => {
  const onSave = vi.fn();
  const text =
    "A long educational answer about diplomatic decisions and military alliances. ".repeat(
      8,
    );
  render(
    <QuestionEditor
      question={{
        ...question,
        options: question.options.map((o, i) => (i === 0 ? { ...o, text } : o)),
      }}
      locked={false}
      busy={false}
      onSave={onSave}
      onRegenerate={vi.fn()}
      onDelete={vi.fn()}
      onMove={vi.fn()}
    />,
  );
  const option = screen.getByLabelText("Option A");
  expect(option.tagName).toBe("TEXTAREA");
  expect((option as HTMLTextAreaElement).value).toBe(text);
  await userEvent
    .setup()
    .click(screen.getByRole("button", { name: "Save question" }));
  expect(onSave.mock.calls[0][0].options[0]).toBe(text);
});
