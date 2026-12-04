import { ConfirmDialog } from "../../components/ui/ConfirmDialog";
import { formatDate } from "../../lib/dates";
import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Check, Clock } from "lucide-react";
import { ErrorMessage, Loading, PageTitle } from "../../components/ui/Feedback";
import { request } from "../../lib/client";
import { useCountdown } from "../../hooks/useCountdown";
import type { Question } from "../quizzes/types";
type Answer = {
  question_id: string;
  selected_option_id: string | null;
  revision: number;
};
type Attempt = {
  id: string;
  quiz_id: string;
  title: string;
  status: string;
  server_now: string;
  deadline_at: string;
  release_at: string;
  questions: Question[];
  answers: Answer[];
};
type Released = {
  status: "released" | "pending" | "locked";
  earned_points?: string;
  max_points?: string;
  accuracy?: string;
  correct_count?: number;
  total_questions?: number;
};
export function AttemptPage() {
  const { id } = useParams(),
    cache = useQueryClient(),
    [current, setCurrent] = useState(0),
    [confirming, setConfirming] = useState(false);
  const attempt = useQuery({
    queryKey: ["attempt", id],
    queryFn: () => request<Attempt>(`/attempts/${id}`),
    refetchInterval: (q) =>
      q.state.data?.status === "in_progress" ? 15000 : false,
  });
  const remaining = useCountdown(
    attempt.data?.deadline_at,
    attempt.data?.server_now,
  );
  const writable =
    attempt.data?.status === "in_progress" &&
    remaining !== null &&
    remaining > 0;
  const result = useQuery({
    queryKey: ["attempt-result", id],
    queryFn: () => request<Released>(`/attempts/${id}/result`),
    enabled: !!attempt.data && !writable,
    refetchInterval: (q) =>
      q.state.data?.status === "released" ? false : 5000,
  });
  const save = useMutation({
    mutationFn: ({
      questionId,
      option,
      revision,
    }: {
      questionId: string;
      option: string;
      revision: number;
    }) =>
      request<Answer>(`/attempts/${id}/answers/${questionId}`, "PUT", {
        selected_option_id: option,
        expected_revision: revision,
      }),
    onSuccess: (a) =>
      cache.setQueryData<Attempt>(["attempt", id], (old) =>
        old
          ? {
              ...old,
              answers: [
                ...old.answers.filter((x) => x.question_id !== a.question_id),
                a,
              ],
            }
          : old,
      ),
    onError: () => cache.invalidateQueries({ queryKey: ["attempt", id] }),
  });
  const submit = useMutation({
    mutationFn: () => request(`/attempts/${id}/submit`, "POST"),
    onSuccess: () => {
      setConfirming(false);
      cache.invalidateQueries({ queryKey: ["attempt", id] });
      cache.invalidateQueries({ queryKey: ["attempt-result", id] });
    },
  });
  if (attempt.isLoading) return <Loading />;
  if (!attempt.data) return <ErrorMessage error={attempt.error} />;
  const a = attempt.data,
    q = a.questions[Math.min(current, a.questions.length - 1)],
    answer = a.answers.find((x) => x.question_id === q?.id),
    answered = a.answers.filter((x) => x.selected_option_id).length;
  if (!writable && remaining !== null)
    return (
      <div className="submission panel">
        <div className="success-mark">
          <Check size={38} />
        </div>
        <h1>
          {result.data?.status === "released"
            ? "Your assessment results"
            : a.status === "in_progress"
              ? "Assessment time has ended"
              : "Quiz submitted!"}
        </h1>
        <p>
          {a.status === "in_progress"
            ? "Your saved answers will be finalized automatically."
            : "Your answers have been recorded."}
        </p>
        <p className="notice">
          {result.data?.status === "released"
            ? `${result.data.earned_points} / ${result.data.max_points} points · ${result.data.accuracy}% accuracy`
            : `Results become available after ${formatDate(a.release_at)} and successful finalization.`}
        </p>
        <ErrorMessage error={attempt.error || result.error} />
        <Link className="primary" to="/dashboard">
          Return to dashboard
        </Link>
      </div>
    );
  return (
    <>
      <div className="assessment-timer-bar">
        <div className="timer" role="timer" aria-label="Time remaining">
          <Clock size={18} />
          {remaining === null
            ? "Synchronizing…"
            : `${Math.floor(remaining / 60)}:${String(remaining % 60).padStart(2, "0")}`}
        </div>
      </div>
      <PageTitle
        title={a.title}
        description="Choose one answer per question. Each choice is saved to the server."
      />
      <ErrorMessage error={attempt.error || save.error || submit.error} />
      <div className="assessment-progress">
        <progress value={answered} max={a.questions.length} />
        <span>
          {answered} of {a.questions.length} answered
        </span>
        <span role="status">
          {save.isPending
            ? "Saving answer…"
            : "Saved answers restored from server"}
        </span>
      </div>
      <nav className="question-nav" aria-label="Questions">
        {a.questions.map((question, index) => (
          <button
            key={question.id}
            className={index === current ? "selected" : ""}
            onClick={() => setCurrent(index)}
            aria-label={`Question ${index + 1}${a.answers.some((x) => x.question_id === question.id && x.selected_option_id) ? ", answered" : ""}`}
          >
            {index + 1}
            {a.answers.some(
              (x) => x.question_id === question.id && x.selected_option_id,
            ) && <span>•</span>}
          </button>
        ))}
      </nav>
      {q && (
        <article className="panel assessment-question">
          <p className="eyebrow">
            QUESTION {current + 1} OF {a.questions.length}
          </p>
          <h2>{q.text}</h2>
          <fieldset disabled={!writable || save.isPending || submit.isPending}>
            <legend className="sr-only">Select your answer</legend>
            {q.options.map((o, index) => (
              <label
                className={`answer-option ${answer?.selected_option_id === o.id ? "chosen" : ""}`}
                key={o.id}
              >
                <input
                  type="radio"
                  name={q.id}
                  checked={answer?.selected_option_id === o.id}
                  onChange={() =>
                    save.mutate({
                      questionId: q.id,
                      option: o.id,
                      revision: answer?.revision ?? 0,
                    })
                  }
                />
                <span>{String.fromCharCode(65 + index)}</span>
                {o.text}
              </label>
            ))}
          </fieldset>
        </article>
      )}
      <div className="actions spread">
        <button
          disabled={current === 0}
          onClick={() => setCurrent(current - 1)}
        >
          Previous question
        </button>
        {current < a.questions.length - 1 ? (
          <button className="primary" onClick={() => setCurrent(current + 1)}>
            Next question
          </button>
        ) : (
          <button
            className="primary"
            disabled={save.isPending || submit.isPending || !writable}
            onClick={() => setConfirming(true)}
          >
            Submit assessment
          </button>
        )}
      </div>
      {confirming && (
        <ConfirmDialog
          title="Submit your assessment?"
          onClose={() => {
            if (!submit.isPending) setConfirming(false);
          }}
        >
          <p>
            You answered {answered} of {a.questions.length} questions.
            Submission locks your answers. Scores stay hidden until the common
            deadline.
          </p>
          <ErrorMessage error={submit.error} />
          <div className="actions">
            <button
              autoFocus
              disabled={submit.isPending}
              onClick={() => setConfirming(false)}
            >
              Keep reviewing
            </button>
            <button
              className="primary"
              disabled={submit.isPending || save.isPending}
              onClick={() => submit.mutate()}
            >
              {submit.isPending ? "Submitting…" : "Confirm submission"}
            </button>
          </div>
        </ConfirmDialog>
      )}
    </>
  );
}
