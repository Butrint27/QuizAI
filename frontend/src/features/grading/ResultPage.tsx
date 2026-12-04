import { useQuery } from "@tanstack/react-query";
import { Link, useParams } from "react-router-dom";
import { api } from "../../api/client";
import { useAuth } from "../auth/context";
import {
  Card,
  PageHeader,
  ErrorState,
  Loading,
  Button,
} from "../../components/ui";
import { formatTime } from "../../lib/time";
import type { Result } from "../assessments/studentTypes";
export function ResultPage() {
  const { id } = useParams();
  const { user } = useAuth();
  const query = useQuery({
    queryKey: ["result", user?.id, id],
    queryFn: () => api<Result>(`/attempts/${id}/result`),
    refetchInterval: (q) =>
      q.state.data?.status === "released" ? false : 2000,
    refetchIntervalInBackground: false,
  });
  if (query.isLoading) return <Loading />;
  if (!query.data)
    return <ErrorState error={query.error} retry={() => query.refetch()} />;
  const r = query.data;
  if (r.status !== "released")
    return (
      <Card>
        <h1>
          {r.status === "not_submitted"
            ? "Assessment not submitted"
            : "Finalizing saved answers"}
        </h1>
        <p role="status">{r.release_condition}</p>
        <p>
          The page checks automatically. Your latest successfully saved answers
          are used when time expires.
        </p>
        <ErrorState error={query.error} />
        <div className="actions">
          <Link to={`/attempts/${id}`}>Return to attempt</Link>
          <Link to="/dashboard">Dashboard</Link>
        </div>
      </Card>
    );
  if (!r.grade || !r.session || !r.questions)
    return (
      <ErrorState
        error={
          new Error(
            "The saved result response is incomplete. Retry loading it.",
          )
        }
        retry={() => query.refetch()}
      />
    );
  const g = r.grade;
  return (
    <>
      <PageHeader
        title={r.session.title}
        description={`${r.session.classroom_name} · ${r.session.subject_name} · ${r.session.teacher_name}`}
      />
      <ErrorState error={query.error} />
      <Card>
        <h2>
          {user?.role === "teacher"
            ? "Student assessment grade"
            : "Your assessment grade"}
        </h2>
        {Boolean(r.corrections?.length) && (
          <div className="notice">
            <h3>Effective grade after correction</h3>
            <p>
              {r.excused
                ? "Excused; excluded from course totals"
                : r.effective_grade
                  ? `${r.effective_grade.letter_grade} · ${r.effective_grade.earned_points}/${r.effective_grade.max_points}`
                  : "Not graded"}
            </p>
            {r.corrections?.map((c, i) => (
              <p key={i}>
                {c.created_at} · {c.reason}
                <br />
                {c.feedback}
              </p>
            ))}
            <p>Original automated result and answer review follow.</p>
          </div>
        )}
        <strong style={{ fontSize: 36 }}>{g.letter_grade}</strong>
        <p>
          <strong>
            {g.earned_points} / {g.max_points} points ·{" "}
            {Number(g.percentage).toFixed(2)}%
          </strong>
        </p>
        <p>
          {g.correct_count} correct · {g.incorrect_count} incorrect ·{" "}
          {g.unanswered_count} unanswered
        </p>
        <p>
          Submitted{" "}
          {r.submitted_at
            ? formatTime(r.submitted_at, r.session.timezone)
            : "—"}
        </p>
        {!r.session.counts_for_credit && (
          <p className="notice">
            Practice / retake: excluded from academic course totals.
          </p>
        )}
        <small>
          Letters use the exact backend ratio and published grading policy.
          Percentages and question shares are rounded for display.
        </small>
      </Card>
      <h2 style={{ marginTop: 28 }}>Question-by-question review</h2>
      <div className="stack">
        {r.questions.map((q, index) => (
          <Card key={q.question_id}>
            <article aria-label={`Question ${index + 1} review`}>
              <h3>
                {index + 1}. {q.text}
              </h3>
              <p>
                <strong>
                  {q.outcome === "correct"
                    ? "Correct"
                    : q.outcome === "incorrect"
                      ? "Incorrect"
                      : "Unanswered"}
                </strong>{" "}
                · {q.earned_points} / {q.max_points} points
              </p>
              <ul className="stack" style={{ listStyle: "none", padding: 0 }}>
                {q.options.map((o) => (
                  <li
                    className={`answer ${o.id === q.correct_option ? "correct" : o.id === q.selected_option ? "incorrect" : ""}`}
                    key={o.id}
                  >
                    {o.id}. {o.text}
                    {o.id === q.selected_option && (
                      <strong> — Your answer</strong>
                    )}
                    {o.id === q.correct_option && (
                      <strong> — Correct answer</strong>
                    )}
                  </li>
                ))}
              </ul>
              {q.selected_option === null && <p>No answer selected.</p>}
              <p className="muted">{q.curriculum}</p>
              <h3>Explanation</h3>
              <p>{q.explanation}</p>
            </article>
          </Card>
        ))}
      </div>
      <div className="actions" style={{ marginTop: 24 }}>
        <Link to="/grades">My grades & history</Link>
        <Link to="/dashboard">Return to dashboard</Link>
        <Button onClick={() => window.print()}>Print result</Button>
      </div>
    </>
  );
}
