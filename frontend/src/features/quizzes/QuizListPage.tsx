import { useState } from "react";
import { Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { request } from "../../lib/client";
import {
  Empty,
  ErrorMessage,
  Loading,
  PageTitle,
} from "../../components/ui/Feedback";
import { formatDate } from "../../lib/dates";
import type { Quiz } from "./types";
export function QuizListPage({ live = false }: { live?: boolean }) {
  const [status, setStatus] = useState("");
  const query = useQuery({
    queryKey: ["quizzes", "teacher"],
    queryFn: () => request<Quiz[]>("/quizzes"),
    refetchInterval: live ? 10000 : false,
  });
  const rows = query.data?.filter(
    (q) =>
      (!live || ["scheduled", "active", "finalizing"].includes(q.status)) &&
      (!status || q.status === status),
  );
  return (
    <>
      <PageTitle
        title={live ? "Live assessments" : "My quizzes"}
        description={
          live
            ? "Monitor participation in scheduled and active assessments."
            : "Review drafts, schedule assessments and open completed reports."
        }
        action={
          <Link className="primary" to="/quizzes/new">
            Create quiz
          </Link>
        }
      />
      <ErrorMessage error={query.error} />
      <label>
        Status
        <select value={status} onChange={(e) => setStatus(e.target.value)}>
          <option value="">All statuses</option>
          {(live
            ? ["scheduled", "active", "finalizing"]
            : [
                "draft",
                "under_review",
                "generating",
                "scheduled",
                "active",
                "finalizing",
                "closed",
                "cancelled",
              ]
          ).map((s) => (
            <option key={s} value={s}>
              {s.replaceAll("_", " ")}
            </option>
          ))}
        </select>
      </label>
      {query.isLoading ? (
        <Loading />
      ) : !rows?.length ? (
        <Empty>
          No {live ? "live assessments" : "quizzes"} match this view.{" "}
          <Link to="/quizzes/new">Create an assessment</Link> or{" "}
          <Link to="/academics/assignments">
            configure teaching assignments
          </Link>
          .
        </Empty>
      ) : (
        <div
          className="table-wrap"
          tabIndex={0}
          role="region"
          aria-label={live ? "Live assessments" : "My quizzes"}
        >
          <table>
            <thead>
              <tr>
                <th>Assessment</th>
                <th>Schedule</th>
                <th>Status</th>
                <th>Actions</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((q) => (
                <tr key={q.id}>
                  <td>
                    {q.title}
                    <small>
                      {q.question_count} questions · {q.max_points} points
                    </small>
                  </td>
                  <td>
                    {formatDate(q.opens_at)}
                    <small>Closes {formatDate(q.closes_at)}</small>
                  </td>
                  <td>
                    <span className="status-badge">
                      {q.status.replaceAll("_", " ")}
                    </span>
                  </td>
                  <td>
                    <Link to={`/quizzes/${q.id}`}>
                      {q.published_at
                        ? "Monitor / report"
                        : "Review / schedule"}
                    </Link>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </>
  );
}
