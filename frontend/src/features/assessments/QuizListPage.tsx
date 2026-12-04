import { useState } from "react";
import { Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { api } from "../../api/client";
import { useAuth } from "../auth/context";
import {
  Card,
  PageHeader,
  Button,
  Loading,
  Empty,
  ErrorState,
  Select,
  Pagination,
} from "../../components/ui";
import type { Quiz } from "./types";
export function QuizListPage() {
  const { user } = useAuth();
  const [filter, setFilter] = useState("all");
  const [offset, setOffset] = useState(0);
  const query = useQuery({
    queryKey: ["quizzes", user?.id, offset],
    queryFn: () => api<Quiz[]>(`/quizzes?offset=${offset}`),
    refetchInterval: 5000,
    refetchIntervalInBackground: false,
  });
  const status = (q: Quiz) =>
    q.status === "archived"
      ? "archived"
      : !q.sessions.length
        ? "draft"
        : q.sessions[0].status === "upcoming"
          ? "scheduled"
          : q.sessions[0].status === "active" ||
              q.sessions[0].status === "finalizing"
            ? "active"
            : "completed";
  return (
    <>
      <PageHeader
        title="Quizzes & assessments"
        description="Reviewed content and independent classroom assessment sessions"
        action={
          <Link to="/quizzes/new">
            <Button variant="primary">Create assessment</Button>
          </Link>
        }
      />
      <ErrorState error={query.error} />
      <Select
        label="Assessment status"
        value={filter}
        onChange={(e) => setFilter(e.target.value)}
      >
        {["all", "draft", "scheduled", "active", "completed", "archived"].map(
          (s) => (
            <option value={s} key={s}>
              {s.charAt(0).toUpperCase() + s.slice(1)}
            </option>
          ),
        )}
      </Select>
      <div style={{ marginTop: 24 }}>
        {query.isLoading ? (
          <Loading />
        ) : !query.data ? (
          <Button onClick={() => query.refetch()}>Retry assessments</Button>
        ) : (
          <div className="cards">
            {query.data
              .filter((q) => filter === "all" || status(q) === filter)
              .map((q) => (
                <Card key={q.id}>
                  <h2>{q.title}</h2>
                  <p>
                    {q.classroom_name} · {q.subject_name}
                  </p>
                  <p>
                    {q.academic_year} · {q.assessment_type} · {status(q)}
                  </p>
                  <p>
                    {q.question_count} questions · {q.max_points} points
                  </p>
                  <Link to={`/quizzes/${q.id}`}>
                    {q.sessions.length ? "View assessment" : "Review draft"}
                  </Link>
                </Card>
              ))}
          </div>
        )}
        {query.data && !query.data.length && (
          <Empty>No assessments yet. Start from covered curriculum.</Empty>
        )}
      </div>
      <Pagination
        offset={offset}
        count={query.data?.length ?? 0}
        setOffset={setOffset}
      />
    </>
  );
}
