import { useForm } from "react-hook-form";
import { z } from "zod";
import { zodResolver } from "@hookform/resolvers/zod";
import { useMutation } from "@tanstack/react-query";
import { api } from "../../api/client";
import {
  Dialog,
  Input,
  Select,
  Textarea,
  Button,
  ErrorState,
} from "../../components/ui";
import type { Question, Scope } from "./types";
const schema = z
  .object({
    scope_id: z.string().min(1),
    text: z.string().trim().min(3).max(2000),
    A: z.string().trim().min(1),
    B: z.string().trim().min(1),
    C: z.string().trim().min(1),
    D: z.string().trim().min(1),
    correct_option: z.enum(["A", "B", "C", "D"]),
    explanation: z.string().trim().min(1),
    difficulty: z.enum(["easy", "medium", "hard"]),
    approved: z.boolean(),
  })
  .refine(
    (v) =>
      new Set([v.A, v.B, v.C, v.D].map((s) => s.toLocaleLowerCase())).size ===
      4,
    { message: "Use four distinct answer options.", path: ["A"] },
  );
type Values = z.infer<typeof schema>;
export function QuestionEditor({
  quizId,
  scope,
  question,
  onClose,
  onSaved,
}: {
  quizId: string;
  scope: Scope[];
  question?: Question;
  onClose: () => void;
  onSaved: () => void;
}) {
  const form = useForm<Values>({
    resolver: zodResolver(schema),
    defaultValues: {
      scope_id: question?.scope_id ?? scope[0]?.id ?? "",
      text: question?.text ?? "",
      A: question?.options.find((o) => o.id === "A")?.text ?? "",
      B: question?.options.find((o) => o.id === "B")?.text ?? "",
      C: question?.options.find((o) => o.id === "C")?.text ?? "",
      D: question?.options.find((o) => o.id === "D")?.text ?? "",
      correct_option: question?.correct_option ?? "A",
      explanation: question?.explanation ?? "",
      difficulty: question?.difficulty ?? "medium",
      approved: false,
    },
  });
  const save = useMutation({
    mutationFn: (v: Values) =>
      api(
        `/quizzes/${quizId}/questions${question ? "/" + question.id : ""}`,
        question ? "PUT" : "POST",
        {
          scope_id: v.scope_id,
          text: v.text,
          options: (["A", "B", "C", "D"] as const).map((id) => ({
            id,
            text: v[id],
          })),
          correct_option: v.correct_option,
          explanation: v.explanation,
          difficulty: v.difficulty,
          approved: v.approved,
        },
      ),
    onSuccess: () => {
      onSaved();
      onClose();
    },
  });
  return (
    <Dialog
      title={question ? "Edit question" : "Add question"}
      onClose={() => {
        if (!save.isPending) onClose();
      }}
    >
      <ErrorState error={save.error} />
      <form
        className="stack"
        onSubmit={form.handleSubmit((v) => save.mutate(v))}
      >
        <Select label="Curriculum" {...form.register("scope_id")}>
          {scope.map((s) => (
            <option value={s.id} key={s.id}>
              {s.chapter_title}
              {s.topic_title ? " · " + s.topic_title : ""}
            </option>
          ))}
        </Select>
        <Textarea label="Question text" {...form.register("text")} />
        {form.formState.errors.text && (
          <p className="error">{form.formState.errors.text.message}</p>
        )}
        <div className="fields">
          {(["A", "B", "C", "D"] as const).map((id) => (
            <Input
              key={id}
              label={`Option ${id}`}
              required
              error={form.formState.errors[id]?.message}
              {...form.register(id)}
            />
          ))}
        </div>
        <div className="fields">
          <Select label="Correct answer" {...form.register("correct_option")}>
            {["A", "B", "C", "D"].map((id) => (
              <option key={id} value={id}>
                Option {id}
              </option>
            ))}
          </Select>
          <Select label="Question difficulty" {...form.register("difficulty")}>
            <option value="easy">Easy</option>
            <option value="medium">Medium</option>
            <option value="hard">Hard</option>
          </Select>
        </div>
        <Textarea
          label="Educational explanation"
          {...form.register("explanation")}
        />
        {form.formState.errors.explanation && (
          <p className="error">{form.formState.errors.explanation.message}</p>
        )}
        <label className="checkbox">
          <input type="checkbox" {...form.register("approved")} />I reviewed
          this question, answer key and explanation.
        </label>
        <Button variant="primary" disabled={save.isPending}>
          Save question
        </Button>
      </form>
    </Dialog>
  );
}
