import { GettingStarted } from "../academics/GettingStarted";
import { useManagement } from "../academics/management";
import { useState } from "react";
import { formatDate } from "../../lib/dates";
import { Link, useNavigate } from "react-router-dom";
import { useMutation, useQuery } from "@tanstack/react-query";
import { BookOpen, ClipboardList, GraduationCap, Plus } from "lucide-react";
import { useAuth } from "../../context/auth";
import { request } from "../../lib/client";
import {
  ErrorMessage,
  Empty,
  Loading,
  PageTitle,
} from "../../components/ui/Feedback";
import { useAcademics } from "../academics/hooks";
import type { Quiz } from "../quizzes/types";
export function DashboardPage() {
  const [subject, setSubject] = useState("");
  const { user } = useAuth(),
    teacher = user?.role === "teacher",
    navigate = useNavigate(),
    academics = useAcademics();
  const management = useManagement(teacher);
  const quizzes = useQuery({
    queryKey: ["quizzes", user?.role],
    queryFn: () => request<Quiz[]>(teacher ? "/quizzes" : "/student/quizzes"),
    refetchInterval: 15000,
  });
  const start = useMutation({
    mutationFn: (id: string) =>
      request<{ id: string }>(`/quizzes/${id}/attempts`, "POST"),
    onSuccess: (a) => navigate(`/attempts/${a.id}`),
  });
  return (
    <>
      <PageTitle
        title={`Welcome back, ${user?.first_name}.`}
        description={
          teacher
            ? "A clear view of your classroom and upcoming assessments."
            : "Your next opportunity to learn starts here."
        }
        action={
          teacher ? (
            <Link className="primary" to="/quizzes/new">
              <Plus size={16} />
              Create quiz
            </Link>
          ) : undefined
        }
      />
      <ErrorMessage
        error={quizzes.error || start.error || academics.context.error}
      />
      {teacher && management.isError && (
        <div>
          <ErrorMessage
            error={
              new Error(
                `Could not load workspace statistics. ${management.error.message}`,
              )
            }
          />
          <button
            onClick={() => management.refetch()}
            disabled={management.isFetching}
          >
            Retry workspace statistics
          </button>
        </div>
      )}
      {teacher && <GettingStarted />}
      <div className="cards stats">
        <article className="card">
          <GraduationCap />
          <strong>
            {teacher
              ? management.isError
                ? "Unavailable"
                : (management.data?.counts.classes ?? "—")
              : (academics.classes.data?.length ?? "—")}
          </strong>
          <p>{teacher ? "Workspace classes" : "Classes"}</p>
        </article>
        <article className="card">
          <BookOpen />
          <strong>
            {teacher
              ? management.isError
                ? "Unavailable"
                : (management.data?.counts.subjects ?? "—")
              : (academics.subjects.data?.length ?? "—")}
          </strong>
          <p>Subjects</p>
        </article>
        <article className="card">
          <ClipboardList />
          <strong>
            {quizzes.isError ? "Unavailable" : (quizzes.data?.length ?? "—")}
          </strong>
          <p>
            {teacher
              ? "Assessments loaded"
              : "Available & previous assessments"}
          </p>
        </article>
      </div>
      {!teacher &&
        academics.context.data?.enrollments.some(
          (e) => e.status === "pending",
        ) && (
          <div className="notice">
            Your enrollment is awaiting teacher approval. Assessments will
            appear after approval.
          </div>
        )}
      <div className="section-heading">
        <h2>{teacher ? "Your assessments" : "My assessments"}</h2>
        <span className="muted">Times shown in Europe/Belgrade</span>
      </div>
      {!teacher && (
        <label>
          Subject
          <select value={subject} onChange={(e) => setSubject(e.target.value)}>
            <option value="">All subjects</option>
            {academics.subjects.data?.map((s) => (
              <option key={s.id} value={s.id}>
                {s.name}
              </option>
            ))}
          </select>
        </label>
      )}
      {quizzes.isError ? (
        <button onClick={() => quizzes.refetch()}>Retry assessment list</button>
      ) : quizzes.isLoading ? (
        <Loading />
      ) : !quizzes.data?.length ? (
        <Empty>
          {teacher ? (
            <>
              <p>
                No assessments yet. Configure your teaching assignment and
                completed curriculum, then create a quiz.
              </p>
              <Link className="secondary" to="/academics/assignments">
                Configure teaching assignment
              </Link>
            </>
          ) : (
            "No assessments are available for your approved classes yet."
          )}
        </Empty>
      ) : (
        <div
          className="table-wrap"
          role="region"
          aria-label="Assessments"
          tabIndex={0}
        >
          <table>
            <thead>
              <tr>
                <th>Assessment</th>
                <th>Subject / Class</th>
                <th>Schedule</th>
                <th>Status</th>
                <th />
              </tr>
            </thead>
            <tbody>
              {quizzes.data
                .filter((q) => !subject || q.subject_id === subject)
                .map((q) => (
                  <tr key={q.id}>
                    <td>
                      <b>{q.title}</b>
                      <small>{q.question_count} questions</small>
                    </td>
                    <td>
                      {
                        academics.subjects.data?.find(
                          (s) => s.id === q.subject_id,
                        )?.name
                      }
                      <small>
                        {
                          academics.classes.data?.find(
                            (c) => c.id === q.class_id,
                          )?.name
                        }
                      </small>
                    </td>
                    <td>
                      {formatDate(q.opens_at)}
                      <small>Closes {formatDate(q.closes_at)}</small>
                    </td>
                    <td>
                      <span className="status-badge">{q.status}</span>
                    </td>
                    <td>
                      {teacher ? (
                        <Link to={`/quizzes/${q.id}`}>Open assessment</Link>
                      ) : q.attempt_id ? (
                        <Link to={`/attempts/${q.attempt_id}`}>
                          View attempt
                        </Link>
                      ) : (
                        <button
                          disabled={
                            start.isPending ||
                            q.status === "closed" ||
                            q.status === "cancelled"
                          }
                          onClick={() => start.mutate(q.id)}
                        >
                          Start assessment
                        </button>
                      )}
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
