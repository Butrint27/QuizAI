import { GenerationProgress } from "./GenerationProgress";
import type { GenerationJobStatus } from "./GenerationProgress";
import { questionPayload } from "./payload";
import { formatDate } from "../../lib/dates";
import { useState } from "react";
import { useParams } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  ErrorMessage,
  Empty,
  Loading,
  PageTitle,
} from "../../components/ui/Feedback";
import { request } from "../../lib/client";
import { QuestionEditor } from "./QuestionEditor";
import type { QuizDetail } from "./types";
type Report = {
  status: string;
  participants: number;
  absent: number;
  completion_rate: string;
  average_accuracy: string;
  rankings: {
    student_id: string;
    student: string;
    earned_points: string;
    accuracy: string;
    rank: number;
  }[];
};
type Monitor = {
  eligible: number;
  not_started: number;
  attempts: { id: string; student: string; status: string }[];
};
export function ReviewQuizPage() {
  const { id } = useParams(),
    cache = useQueryClient(),
    [notice, setNotice] = useState("");
  const quiz = useQuery({
    queryKey: ["quiz", id],
    queryFn: () => request<QuizDetail>(`/quizzes/${id}`),
    refetchInterval: (q) =>
      q.state.data?.status === "generating" ? 3000 : false,
  });
  const jobs = useQuery({
    queryKey: ["jobs", id],
    queryFn: () => request<GenerationJobStatus[]>(`/ai/quizzes/${id}/jobs`),
    refetchInterval: quiz.data?.status === "generating" ? 3000 : false,
  });
  const monitor = useQuery({
    queryKey: ["monitor", id],
    queryFn: () => request<Monitor>(`/quizzes/${id}/monitor`),
    enabled: !!quiz.data?.published_at,
    refetchInterval:
      quiz.data?.published_at && quiz.data?.status !== "closed" ? 10000 : false,
  });
  const report = useQuery({
    queryKey: ["report", id],
    queryFn: () => request<Report>(`/quizzes/${id}/report`),
    enabled: quiz.data?.status === "closed",
  });
  const action = useMutation({
    mutationFn: ({
      path,
      method = "POST",
      body,
    }: {
      path: string;
      method?: string;
      body?: unknown;
    }) => request(path, method, body),
    onSuccess: () => {
      setNotice("Changes saved.");
      cache.invalidateQueries({ queryKey: ["quiz", id] });
      cache.invalidateQueries({ queryKey: ["jobs", id] });
    },
  });
  const approveAll = useMutation({
    mutationFn: async () => {
      for (const q of quiz.data!.questions)
        await request(
          `/quizzes/${id}/questions/${q.id}`,
          "PUT",
          questionPayload(q, true),
        );
    },
    onSuccess: () => cache.invalidateQueries({ queryKey: ["quiz", id] }),
  });
  if (quiz.isLoading) return <Loading />;
  if (!quiz.data) return <ErrorMessage error={quiz.error} />;
  const q = quiz.data,
    locked =
      !!q.published_at || q.status === "generating" || q.status === "cancelled",
    busy = action.isPending || approveAll.isPending;
  const move = (questionId: string, direction: number) => {
    const ids = q.questions.map((x) => x.id);
    const current = ids.indexOf(questionId),
      next = current + direction;
    if (next < 0 || next >= ids.length) return;
    [ids[current], ids[next]] = [ids[next], ids[current]];
    action.mutate({
      path: `/quizzes/${id}/order`,
      method: "PUT",
      body: { question_ids: ids },
    });
  };
  return (
    <>
      <PageTitle
        title={q.title}
        description={`${q.question_count} questions · ${q.max_points} points · ${q.status}`}
      />
      <ErrorMessage
        error={
          quiz.error ||
          jobs.error ||
          action.error ||
          approveAll.error ||
          monitor.error ||
          report.error
        }
      />
      {notice && (
        <p role="status" className="notice">
          {notice}
        </p>
      )}
      {!locked && (
        <div className="actions">
          <button
            className="primary"
            disabled={busy}
            onClick={() =>
              action.mutate({ path: `/ai/quizzes/${id}/jobs`, body: {} })
            }
          >
            Generate{" "}
            {q.questions.length
              ? "all questions again"
              : "questions with Ollama"}
          </button>
          {q.questions.length > 0 && (
            <button disabled={busy} onClick={() => approveAll.mutate()}>
              Approve all reviewed questions
            </button>
          )}
        </div>
      )}
      <GenerationProgress
        job={jobs.data?.[0]}
        busy={busy}
        onRetry={(jobId) =>
          action.mutate({ path: `/ai/jobs/${jobId}/retry`, body: {} })
        }
      />
      {q.questions.length === 0 ? (
        <Empty>
          No questions yet. Start the generation worker, then request questions.
        </Empty>
      ) : (
        q.questions.map((question) => (
          <QuestionEditor
            key={`${question.id}:${question.text}:${question.is_approved}`}
            question={question}
            scope={q.scope}
            locked={locked}
            busy={busy}
            onSave={(body) =>
              action.mutate({
                path: `/quizzes/${id}/questions/${question.id}`,
                method: "PUT",
                body,
              })
            }
            onRegenerate={() =>
              action.mutate({
                path: `/ai/quizzes/${id}/jobs`,
                body: { question_id: question.id },
              })
            }
            onDelete={() => {
              if (window.confirm("Delete this draft question?"))
                action.mutate({
                  path: `/quizzes/${id}/questions/${question.id}`,
                  method: "DELETE",
                });
            }}
            onMove={(direction) => move(question.id, direction)}
          />
        ))
      )}
      {!locked && (
        <form
          className="panel"
          onSubmit={(e) => {
            e.preventDefault();
            const f = new FormData(e.currentTarget);
            action.mutate({
              path: `/quizzes/${id}/publish`,
              body: {
                opens_at: new Date(String(f.get("opens"))).toISOString(),
                closes_at: new Date(String(f.get("closes"))).toISOString(),
              },
            });
          }}
        >
          <h2>Review & schedule</h2>
          <p className="muted">
            Enter times in your browser timezone. Published questions and
            schedules become immutable.
          </p>
          <div className="form-grid">
            <label>
              Opens at
              <input name="opens" type="datetime-local" required />
            </label>
            <label>
              Closes at
              <input name="closes" type="datetime-local" required />
            </label>
          </div>
          <button
            className="primary"
            disabled={
              busy ||
              q.questions.length !== q.question_count ||
              q.questions.some((x) => !x.is_approved)
            }
          >
            Publish assessment
          </button>
        </form>
      )}
      {q.published_at && (
        <div className="panel">
          <h2>Assessment participation</h2>
          <p>
            Opens {formatDate(q.opens_at)} · Closes {formatDate(q.closes_at)}
          </p>
          <p>
            {monitor.data?.eligible ?? "—"} currently eligible ·{" "}
            {monitor.data?.not_started ?? "—"} not started
          </p>
          {monitor.data?.attempts.map((a) => (
            <p key={a.id}>
              {a.student} <span className="status-badge">{a.status}</span>
            </p>
          ))}
          <p className="muted">
            Scores are released after the common deadline and successful
            finalization.
          </p>
        </div>
      )}
      {report.data?.status === "released" && (
        <div className="panel">
          <h2>Released assessment report</h2>
          <p>
            {report.data.participants} participants · {report.data.absent}{" "}
            absent · {report.data.completion_rate}% completion
          </p>
          <p>Average accuracy {report.data.average_accuracy}%</p>
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Rank</th>
                  <th>Student</th>
                  <th>Points</th>
                  <th>Accuracy</th>
                </tr>
              </thead>
              <tbody>
                {report.data.rankings.map((r) => (
                  <tr key={r.student_id}>
                    <td>{r.rank}</td>
                    <td>{r.student}</td>
                    <td>{r.earned_points}</td>
                    <td>{r.accuracy}%</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="muted">
            Equal point totals share a rank. Rankings apply only to this
            assessment. Up to 100 students are shown; the report API supports
            pagination.
          </p>
        </div>
      )}
      {!["cancelled", "closed", "finalizing"].includes(q.status) && (
        <details className="panel">
          <summary>Cancel assessment</summary>
          <form
            className="inline-form"
            onSubmit={(e) => {
              e.preventDefault();
              const reason = new FormData(e.currentTarget).get("reason");
              if (window.confirm("Cancel this assessment for all students?"))
                action.mutate({
                  path: `/quizzes/${id}/cancel`,
                  body: { reason },
                });
            }}
          >
            <label>
              Reason
              <input name="reason" required maxLength={500} />
            </label>
            <button disabled={busy}>Cancel assessment</button>
          </form>
        </details>
      )}
    </>
  );
}
