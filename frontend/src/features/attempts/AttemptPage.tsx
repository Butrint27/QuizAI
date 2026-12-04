import { useState } from "react";
import { Link, Navigate, useNavigate, useParams } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "../../api/client";
import { useAuth } from "../auth/context";
import { useCountdown } from "../../hooks/useServerClock";
import {
  Button,
  Card,
  Dialog,
  ErrorState,
  Loading,
  PageHeader,
} from "../../components/ui";
import type { Attempt, SavedAnswer, Result } from "../assessments/studentTypes";
export function AttemptPage() {
  const { id } = useParams();
  const { user } = useAuth();
  const cache = useQueryClient();
  const navigate = useNavigate();
  const [current, setCurrent] = useState(0);
  const [confirm, setConfirm] = useState(false);
  const [local, setLocal] = useState<Record<string, string | null>>({});
  const key = ["attempt", user?.id, id];
  const query = useQuery({
    queryKey: key,
    queryFn: () => api<Attempt>(`/attempts/${id}`),
    refetchInterval: (q) =>
      q.state.data?.status === "in_progress" ? 5000 : false,
    refetchIntervalInBackground: false,
  });
  const remaining = useCountdown(
    query.data?.deadline_at,
    query.data?.server_now,
  );
  const save = useMutation({
    mutationFn: ({
      question,
      choice,
      revision,
    }: {
      question: string;
      choice: SavedAnswer["option_id"];
      revision: number;
    }) =>
      api<SavedAnswer>(`/attempts/${id}/answers/${question}`, "PUT", {
        option_id: choice,
        expected_revision: revision,
      }),
    onMutate: () => cache.cancelQueries({ queryKey: key }),
    onSuccess: (answer) =>
      cache.setQueryData<Attempt>(key, (old) =>
        old
          ? {
              ...old,
              answers: [
                ...old.answers.filter(
                  (a) => a.question_id !== answer.question_id,
                ),
                answer,
              ],
            }
          : old,
      ),
    onError: () => {
      cache.invalidateQueries({ queryKey: key });
    },
    onSettled: (_result, _error, input) =>
      setLocal((old) => {
        const copy = { ...old };
        delete copy[input.question];
        return copy;
      }),
  });
  const submit = useMutation({
    mutationFn: () =>
      api<{ attempt_id: string; result: Result }>(
        `/attempts/${id}/submit`,
        "POST",
      ),
    onSuccess: (response) => {
      cache.setQueryData(["result", user?.id, id], response.result);
      cache.invalidateQueries({ queryKey: ["student-workspace"] });
      cache.invalidateQueries({ queryKey: ["student-sessions"] });
      cache.invalidateQueries({ queryKey: ["student-history"] });
      navigate(`/attempts/${id}/results`, { replace: true });
    },
  });
  if (query.isLoading) return <Loading />;
  if (!query.data)
    return <ErrorState error={query.error} retry={() => query.refetch()} />;
  const a = query.data;
  const q = a.questions[Math.min(current, a.questions.length - 1)];
  const answered = a.answers.filter((v) => v.option_id !== null).length;
  const writable =
    a.can_answer &&
    a.status === "in_progress" &&
    remaining !== null &&
    remaining > 0;
  if (a.status !== "in_progress" || (remaining !== null && remaining <= 0))
    return <Navigate to={`/attempts/${id}/results`} replace />;
  if (!a.can_answer)
    return (
      <Card>
        <h1>Attempt access changed</h1>
        <p>
          Your saved answers remain preserved, but your current classroom
          membership or assessment state does not permit more changes.
        </p>
        <Link to={`/attempts/${id}/results`}>View submission status</Link>
      </Card>
    );
  const answer = a.answers.find((v) => v.question_id === q?.id);
  const selected =
    q && Object.prototype.hasOwnProperty.call(local, q.id)
      ? local[q.id]
      : answer?.option_id;
  const choose = (choice: SavedAnswer["option_id"]) => {
    setLocal((old) => ({ ...old, [q.id]: choice }));
    save.mutate({ question: q.id, choice, revision: answer?.revision ?? 0 });
  };
  return (
    <>
      <PageHeader
        title={a.session.title}
        description={`${a.session.classroom_name} · ${a.session.subject_name}`}
        action={
          <strong role="timer" aria-label="Time remaining">
            {remaining === null
              ? "Synchronizing…"
              : `${Math.floor(remaining / 60)}:${String(remaining % 60).padStart(2, "0")}`}
          </strong>
        }
      />
      <ErrorState error={query.error || save.error || submit.error} />
      <p role="status">
        {save.isPending
          ? "Saving answer…"
          : save.isError
            ? "Your last choice was not saved. Only server-saved answers count."
            : `${answered} of ${a.questions.length} answers saved`}
      </p>
      <nav
        className="actions"
        aria-label="Question navigation"
        style={{ marginBottom: 20 }}
      >
        {a.questions.map((q, index) => (
          <Button
            key={q.id}
            variant={index === current ? "primary" : ""}
            onClick={() => setCurrent(index)}
            aria-label={`Question ${index + 1}${a.answers.some((v) => v.question_id === q.id && v.option_id) ? ", answered" : ""}`}
          >
            {index + 1}
          </Button>
        ))}
      </nav>
      {q && (
        <Card>
          <h2>
            Question {current + 1} of {a.questions.length}
          </h2>
          <h3>{q.text}</h3>
          <fieldset
            disabled={!writable || save.isPending || submit.isPending}
            className="stack"
          >
            <legend>Choose one answer</legend>
            {q.options.map((o) => (
              <label
                className={`answer ${selected === o.id ? "selected" : ""}`}
                key={o.id}
              >
                <input
                  type="radio"
                  name={q.id}
                  checked={selected === o.id}
                  onChange={() => choose(o.id)}
                />
                <span>
                  <strong>{o.id}.</strong> {o.text}
                </span>
              </label>
            ))}
            <Button
              type="button"
              disabled={!selected || save.isPending}
              onClick={() => choose(null)}
            >
              Clear answer
            </Button>
          </fieldset>
        </Card>
      )}
      <div className="actions between" style={{ marginTop: 24 }}>
        <Button
          disabled={current === 0}
          onClick={() => setCurrent(current - 1)}
        >
          Previous question
        </Button>
        {current < a.questions.length - 1 ? (
          <Button variant="primary" onClick={() => setCurrent(current + 1)}>
            Next question
          </Button>
        ) : (
          <Button
            variant="primary"
            disabled={!writable || save.isPending || submit.isPending}
            onClick={() => setConfirm(true)}
          >
            Submit assessment
          </Button>
        )}
      </div>
      {confirm && (
        <Dialog
          title="Submit your assessment?"
          onClose={() => {
            if (!submit.isPending) setConfirm(false);
          }}
        >
          <p>
            {answered} of {a.questions.length} questions answered. Submission
            locks your answers and immediately calculates your individual grade.
          </p>
          <ErrorState error={submit.error} />
          <div className="actions">
            <Button
              disabled={submit.isPending}
              onClick={() => setConfirm(false)}
            >
              Keep reviewing
            </Button>
            <Button
              variant="primary"
              disabled={save.isPending || submit.isPending}
              onClick={() => submit.mutate()}
            >
              Confirm submission
            </Button>
          </div>
        </Dialog>
      )}
    </>
  );
}
