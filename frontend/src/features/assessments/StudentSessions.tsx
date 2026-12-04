import { useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { useMutation, useQuery } from "@tanstack/react-query";
import { useNavigate } from "react-router-dom";
import { api } from "../../api/client";
import { useAuth } from "../auth/context";
import { useCountdown } from "../../hooks/useServerClock";
import { formatTime } from "../../lib/time";
import {
  Card,
  PageHeader,
  Button,
  Loading,
  ErrorState,
  Empty,
  Select,
  Pagination,
} from "../../components/ui";
import type { StudentSession } from "./studentTypes";
export function StudentSessionCard({
  session: s,
  onEnter,
  busy,
}: {
  session: StudentSession;
  onEnter: () => void;
  busy: boolean;
}) {
  const remaining = useCountdown(s.closes_at, s.server_now);
  return (
    <Card>
      <article data-session-id={s.id}>
        <h2>{s.title}</h2>
        <p>
          {s.classroom_name} · {s.subject_name} · {s.teacher_name}
        </p>
        <p>
          {s.question_count} questions · {s.max_points} points ·{" "}
          {s.group.replace("_", " ")}
        </p>
        <p>
          Opens {formatTime(s.opens_at, s.timezone)}
          <br />
          Closes {formatTime(s.closes_at, s.timezone)}
        </p>
        {(s.can_enter || s.can_resume) && (
          <p role="timer" aria-label="Time remaining">
            Time remaining:{" "}
            {remaining === null
              ? "Synchronizing…"
              : `${Math.floor(remaining / 60)}:${String(remaining % 60).padStart(2, "0")}`}
          </p>
        )}
        {s.grade && (
          <p>
            <strong>{s.grade.letter_grade}</strong> · {s.grade.earned_points}/
            {s.grade.max_points} · {Number(s.grade.percentage).toFixed(2)}%
          </p>
        )}
        {s.source_session_id && (
          <p className="muted">
            Retake ·{" "}
            {s.counts_for_credit
              ? "Explicit additional credit"
              : "Practice; no additional academic credit"}
          </p>
        )}
        {s.can_enter || s.can_resume ? (
          <Button
            variant="primary"
            disabled={busy || remaining === null || remaining <= 0}
            onClick={onEnter}
          >
            {s.can_resume ? "Resume quiz" : "Start Quiz"}
          </Button>
        ) : s.attempt_id ? (
          <Link to={`/attempts/${s.attempt_id}/results`}>
            View results / saved submission
          </Link>
        ) : s.grade ? (
          <Link to="/grades">View corrected grade &amp; history</Link>
        ) : (
          <p className="muted">
            {s.group === "missing"
              ? "Missing — no attempt was started. No automatic zero grade."
              : s.access_reason}
          </p>
        )}
      </article>
    </Card>
  );
}
export function StudentSessions() {
  const [params] = useSearchParams();
  const { user } = useAuth();
  const navigate = useNavigate();
  const [offset, setOffset] = useState(0);
  const [filter, setFilter] = useState("all");
  const query = useQuery({
    queryKey: ["student-sessions", user?.id, offset],
    queryFn: () => api<StudentSession[]>(`/student/sessions?offset=${offset}`),
    refetchInterval: 5000,
    refetchIntervalInBackground: false,
  });
  const enter = useMutation({
    mutationFn: (id: string) =>
      api<{ id: string }>(`/student/sessions/${id}/attempts`, "POST"),
    onSuccess: (a) => navigate(`/attempts/${a.id}`),
  });
  return (
    <>
      <PageHeader
        title="My quizzes"
        description="Your classroom assessments and saved attempts"
      />
      <ErrorState error={query.error || enter.error} />
      <Select
        label="Assessment group"
        value={filter}
        onChange={(e) => setFilter(e.target.value)}
      >
        {[
          "all",
          "available",
          "upcoming",
          "in_progress",
          "completed",
          "missing",
          "excused",
        ].map((s) => (
          <option key={s} value={s}>
            {s.replace("_", " ")}
          </option>
        ))}
      </Select>
      <div style={{ marginTop: 24 }}>
        {query.isLoading ? (
          <Loading />
        ) : !query.data ? (
          <Button onClick={() => query.refetch()}>Retry assessments</Button>
        ) : (
          <div className="cards">
            {query.data
              .filter(
                (s) =>
                  (!params.get("subject") ||
                    s.subject_id === params.get("subject")) &&
                  (filter === "all" || s.group === filter),
              )
              .map((s) => (
                <StudentSessionCard
                  session={s}
                  busy={enter.isPending}
                  onEnter={() => enter.mutate(s.id)}
                  key={s.id}
                />
              ))}
          </div>
        )}
        {query.data &&
          (!query.data.length ||
            !query.data.some(
              (s) =>
                (!params.get("subject") ||
                  s.subject_id === params.get("subject")) &&
                (filter === "all" || s.group === filter),
            )) && (
            <Empty>
              No assessments in this group. Classroom enrollment must be
              approved.
            </Empty>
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
