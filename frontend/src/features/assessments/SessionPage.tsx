import { useRef, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "../../api/client";
import { useAuth } from "../auth/context";
import {
  Card,
  PageHeader,
  Button,
  Dialog,
  Loading,
  ErrorState,
} from "../../components/ui";
import { formatTime } from "../../lib/time";
import { SessionControls } from "./SessionControls";
import { ScheduleForm } from "./ScheduleForm";
import type { Monitor } from "./monitorTypes";
import type { Session } from "./types";
export function SessionPage() {
  const { id } = useParams();
  return <SessionMonitor key={id} id={id!} />;
}
function SessionMonitor({ id }: { id: string }) {
  const { user } = useAuth();
  const cache = useQueryClient();
  const navigate = useNavigate();
  const [reopening, setReopening] = useState(false);
  const [ack, setAck] = useState(false);
  const [credit, setCredit] = useState(false);
  const key = useRef(crypto.randomUUID());
  const query = useQuery({
    queryKey: ["session", user?.id, id],
    queryFn: () => api<Monitor>(`/sessions/${id}/monitor`),
    refetchInterval: 5000,
    refetchIntervalInBackground: false,
  });
  const reopen = useMutation({
    mutationFn: (body: unknown) =>
      api<Session>(`/sessions/${id}/reopen`, "POST", body),
    onSuccess: (s) => {
      cache.invalidateQueries({ queryKey: ["quizzes"] });
      navigate(`/sessions/${s.id}`);
    },
  });
  if (query.isLoading) return <Loading />;
  if (!query.data)
    return <ErrorState error={query.error} retry={() => query.refetch()} />;
  const s = query.data;
  return (
    <>
      <PageHeader
        title={s.title}
        description={`${s.classroom_name} · ${s.subject_name} · ${s.status}`}
      />
      <ErrorState error={query.error} />
      <Card>
        <h2>Assessment schedule</h2>
        <p>Opens {formatTime(s.opens_at, s.timezone)}</p>
        <p>
          Closes {formatTime(s.closes_at, s.timezone)} · {s.timezone}
        </p>
        <p>
          {s.question_count} approved questions · {s.max_points} points
        </p>
        <p>
          Gradebook:{" "}
          {s.counts_for_credit
            ? "Included"
            : "Practice; excluded from academic credit"}
        </p>
        <p>Results are released immediately after each student submits.</p>
        <SessionControls session={s} />
        <div className="actions">
          <Link to={`/quizzes/${s.quiz_id}`}>View approved question set</Link>
          {s.source_session_id && (
            <Link to={`/sessions/${s.source_session_id}`}>
              Original assessment session
            </Link>
          )}
          {["closed", "archived"].includes(s.status) && (
            <Button variant="primary" onClick={() => setReopening(true)}>
              Reopen assessment
            </Button>
          )}
        </div>
      </Card>
      <div className="cards" style={{ marginTop: 24 }}>
        {[
          ["Eligible students", s.eligible_count],
          ["Not started", s.not_started],
          ["Participating", s.participating],
          ["Submitted", s.submitted_count],
        ].map(([name, value]) => (
          <Card key={name}>
            <h2>{name}</h2>
            <strong>{value}</strong>
          </Card>
        ))}
      </div>
      <Card>
        <h2>Live participation & grades</h2>
        <div
          className="table-wrap"
          role="region"
          aria-label="Assessment participants"
          tabIndex={0}
        >
          <table>
            <thead>
              <tr>
                <th>Student</th>
                <th>Status</th>
                <th>Grade</th>
                <th>Points</th>
              </tr>
            </thead>
            <tbody>
              {s.participants.map((p) => (
                <tr key={p.id}>
                  <td>
                    {p.student_name}
                    {!p.currently_eligible && (
                      <small>Historical participant</small>
                    )}
                  </td>
                  <td>{p.status}</td>
                  <td>
                    {p.grade ? (
                      <Link to={`/attempts/${p.attempt_id}/results`}>
                        {p.grade.letter_grade}
                      </Link>
                    ) : (
                      "Not graded"
                    )}
                  </td>
                  <td>
                    {p.grade
                      ? `${p.grade.earned_points}/${p.grade.max_points}`
                      : "—"}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>
      {reopening && (
        <Dialog
          title="Reopen assessment"
          onClose={() => {
            if (!reopen.isPending) setReopening(false);
          }}
        >
          <p>
            Reuses the approved content without AI generation. A new independent
            session preserves the original attempts and grades.
          </p>
          <label className="checkbox">
            <input
              type="checkbox"
              checked={credit}
              onChange={(e) => setCredit(e.target.checked)}
              disabled={s.assessment_type === "practice" || reopen.isPending}
            />
            Count this retake as additional academic credit (explicit decision)
          </label>
          <label className="checkbox">
            <input
              type="checkbox"
              checked={ack}
              onChange={(e) => setAck(e.target.checked)}
            />
            I understand students may already know the released answers and
            intentionally reuse these questions.
          </label>
          <ErrorState error={reopen.error} />
          <ScheduleForm
            duration={s.configured_duration_minutes}
            timezone={s.timezone}
            serverNow={s.server_now}
            busy={reopen.isPending}
            label="Confirm reopening"
            reasons={
              ack
                ? []
                : ["Acknowledge previously released answers before reopening."]
            }
            summary={{
              title: s.title,
              classroom: s.classroom_name,
              subject: s.subject_name,
              questions: s.question_count,
              points: s.max_points,
              eligible: s.current_eligible_count,
            }}
            onConfirm={(body) =>
              reopen.mutate({
                ...body,
                request_id: key.current,
                counts_for_credit: credit,
                acknowledge_reused_answers: ack,
              })
            }
          />
        </Dialog>
      )}
    </>
  );
}
