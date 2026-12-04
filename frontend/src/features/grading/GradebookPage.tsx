import { useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api, exportCsv } from "../../api/client";
import { useAuth } from "../auth/context";
import type { Session } from "../assessments/types";
import type { Grade } from "../assessments/studentTypes";

import {
  Button,
  Card,
  Dialog,
  Input,
  Select,
  Textarea,
  PageHeader,
  Loading,
  ErrorState,
  Empty,
} from "../../components/ui";
import { formatTime } from "../../lib/time";
type Entry = {
  participant_id: string;
  student_id: string;
  student_name: string;
  session: Session;
  attempt_id: string | null;
  status: string;
  grade: Grade | null;
  excused: boolean;
  corrected: boolean;
  counts_in_course: boolean;
  correction_history?: {
    created_at: string;
    reason: string;
    feedback: string;
  }[];
};
type Course = {
  subject_name: string;
  academic_year: string;
  earned_points: string;
  max_points: string;
  percentage: string | null;
  letter_grade: string | null;
  grade_points: string | null;
  included_assessments: number;
  missing: number;
  excused: number;
  excluded_practice: number;
};
type Report = {
  entries: Entry[];
  total: number;
  courses?: Course[];
  years?: {
    academic_year_id: string;
    gpa: string | null;
    graded_subjects: number;
    provisional: boolean;
  }[];
  policy?: string;
};
export function GradebookPage() {
  const { user } = useAuth();
  const teacher = user?.role === "teacher";
  const [params, setParams] = useSearchParams();
  const [correction, setCorrection] = useState<Entry | null>(null);
  const [offset, setOffset] = useState(0);
  const [view, setView] = useState("matrix");
  const filter = params.toString();
  const options = useQuery({
    queryKey: ["grade-filters", user?.id],
    queryFn: () =>
      api<Record<string, { value: string; label: string }[]>>(
        "/grades/filters",
      ),
  });
  const query = useQuery({
    queryKey: ["gradebook", user?.id, filter, offset],
    queryFn: () =>
      api<Report>(
        `${teacher ? "/gradebook" : "/student/grades"}?${filter}&offset=${offset}`,
      ),
    refetchInterval: 5000,
    refetchIntervalInBackground: false,
  });
  const download = useMutation({
    mutationFn: () => exportCsv("/gradebook/export?" + filter),
  });
  const entries = query.data?.entries ?? [];
  const sessions = [
    ...new Map(entries.map((e) => [e.session.id, e.session])).values(),
  ];
  const students = [
    ...new Map(entries.map((e) => [e.student_id, e.student_name])).entries(),
  ];
  const set = (key: string, value: string) => {
    setOffset(0);
    const copy = new URLSearchParams(params);
    if (value) copy.set(key, value);
    else copy.delete(key);
    setParams(copy);
  };
  return (
    <>
      <PageHeader
        title={teacher ? "Gradebook" : "My grades"}
        description={
          teacher
            ? "Your subject assessments, participation and auditable corrections"
            : "Your saved grades, practice history and provisional subject progress"
        }
        action={
          teacher ? (
            <Button
              disabled={download.isPending}
              onClick={() => download.mutate()}
            >
              Export filtered CSV
            </Button>
          ) : undefined
        }
      />
      <ErrorState error={query.error || options.error || download.error} />
      <Card>
        <div className="form-grid">
          {options.data &&
            Object.entries({
              academic_year_id: "Academic year",
              semester_id: "Semester",
              classroom_id: "Classroom",
              subject_id: "Subject",
              session_id: "Assessment",
              ...(teacher ? { student_id: "Student" } : {}),
            }).map(([key, label]) => (
              <Select
                key={key}
                label={label + " filter"}
                value={params.get(key) ?? ""}
                onChange={(e) => set(key, e.target.value)}
              >
                <option value="">All {label.toLowerCase()}s</option>
                {options.data![key]?.map((o) => (
                  <option key={o.value} value={o.value}>
                    {o.label}
                  </option>
                ))}
              </Select>
            ))}
          <Select
            label="Assessment type filter"
            value={params.get("assessment_type") ?? ""}
            onChange={(e) => set("assessment_type", e.target.value)}
          >
            <option value="">All types</option>
            {["practice", "quiz", "test", "midterm", "final"].map((t) => (
              <option key={t}>{t}</option>
            ))}
          </Select>
          <Input
            label="From date"
            type="date"
            value={params.get("from_date") ?? ""}
            onChange={(e) => set("from_date", e.target.value)}
          />
          <Input
            label="To date"
            type="date"
            value={params.get("to_date") ?? ""}
            onChange={(e) => set("to_date", e.target.value)}
          />
          {teacher && (
            <Select
              label="Gradebook view"
              value={view}
              onChange={(e) => setView(e.target.value)}
            >
              <option value="matrix">Student assessment matrix</option>
              <option value="list">Detailed entries</option>
            </Select>
          )}
        </div>
        <Button
          onClick={() => {
            setParams({});
            setOffset(0);
          }}
        >
          Clear filters
        </Button>
      </Card>
      {!teacher && query.data?.courses && (
        <>
          <h2>Subject progress</h2>
          <p>{query.data.policy}</p>
          <div className="cards">
            {query.data.courses.map((c, i) => (
              <Card key={i}>
                <h3>{c.subject_name}</h3>
                <p>{c.academic_year}</p>
                <strong>
                  {c.letter_grade ?? "Not graded"} · {c.earned_points}/
                  {c.max_points}
                </strong>
                <p>
                  {c.included_assessments} graded credit entries · {c.missing}{" "}
                  missing · {c.excused} excused · {c.excluded_practice} practice
                </p>
              </Card>
            ))}
          </div>
          {query.data.years?.map((y) => (
            <p key={y.academic_year_id}>
              <strong>
                Provisional GPA: {y.gpa ?? "Not yet available"} / 4.00
              </strong>{" "}
              · {y.graded_subjects} graded subjects · year{" "}
              {
                options.data?.academic_year_id?.find(
                  (x) => x.value === y.academic_year_id,
                )?.label
              }
            </p>
          ))}
        </>
      )}
      {query.isLoading ? (
        <Loading />
      ) : !entries.length ? (
        <Empty>
          No grade entries match these filters. Never-started work stays missing
          without an automatic zero.
        </Empty>
      ) : teacher && view === "matrix" ? (
        <Card>
          <div
            className="table-wrap"
            role="region"
            aria-label="Gradebook matrix"
            tabIndex={0}
          >
            <table>
              <thead>
                <tr>
                  <th>Student</th>
                  {sessions.map((s) => (
                    <th key={s.id}>
                      <Link to={`/sessions/${s.id}`}>{s.title}</Link>
                      <small>
                        {s.subject_name} · {s.classroom_name}
                        {s.source_session_id ? " · Retake" : ""}
                      </small>
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {students.map(([id, name]) => (
                  <tr key={id}>
                    <th>{name}</th>
                    {sessions.map((s) => {
                      const e = entries.find(
                        (e) => e.student_id === id && e.session.id === s.id,
                      );
                      return (
                        <td key={s.id}>
                          {e ? (
                            <Button onClick={() => setCorrection(e)}>
                              {e.excused
                                ? "Excused"
                                : e.grade
                                  ? `${e.grade.letter_grade} · ${e.grade.earned_points}/${e.grade.max_points}`
                                  : e.status}
                              {e.corrected ? " *" : ""}
                            </Button>
                          ) : (
                            "—"
                          )}
                        </td>
                      );
                    })}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      ) : (
        <div className="stack">
          {entries.map((e) => (
            <Card key={e.participant_id}>
              <h2>{e.session.title}</h2>
              <p>
                {teacher ? e.student_name + " · " : ""}
                {e.session.subject_name} · {e.session.classroom_name} ·{" "}
                {e.session.academic_year} · Semester {e.session.semester_number}
              </p>
              <p>
                {formatTime(e.session.opens_at, e.session.timezone)} ·{" "}
                {e.status}
                {e.corrected ? " · Corrected" : ""}
              </p>
              <strong>
                {e.excused
                  ? "Excused"
                  : e.grade
                    ? `${e.grade.letter_grade} · ${e.grade.earned_points}/${e.grade.max_points} · ${Number(e.grade.percentage).toFixed(2)}%`
                    : "Not graded"}
              </strong>
              <p>
                {e.counts_in_course
                  ? "Included in course totals"
                  : "Excluded from course totals"}
              </p>
              {e.correction_history?.map((c, i) => (
                <p key={i}>
                  {c.created_at} · {c.reason}
                  <br />
                  {c.feedback}
                </p>
              ))}
              <div className="actions">
                {e.attempt_id && (
                  <Link to={`/attempts/${e.attempt_id}/results`}>
                    Review saved result
                  </Link>
                )}
                {teacher && (
                  <Button onClick={() => setCorrection(e)}>
                    Correct / excuse grade
                  </Button>
                )}
              </div>
            </Card>
          ))}
        </div>
      )}
      <nav className="pagination" aria-label="Gradebook pagination">
        <Button
          disabled={!offset}
          onClick={() => setOffset(Math.max(0, offset - 100))}
        >
          Previous
        </Button>
        <span>{query.data?.total ?? 0} entries</span>
        <Button
          disabled={offset + 100 >= (query.data?.total ?? 0)}
          onClick={() => setOffset(offset + 100)}
        >
          Next
        </Button>
      </nav>
      {correction && (
        <CorrectionDialog
          entry={correction}
          onClose={() => setCorrection(null)}
        />
      )}
    </>
  );
}
function CorrectionDialog({
  entry,
  onClose,
}: {
  entry: Entry;
  onClose: () => void;
}) {
  const cache = useQueryClient();
  const [mode, setMode] = useState("points");
  const [points, setPoints] = useState(entry.grade?.earned_points ?? "");
  const [reason, setReason] = useState("");
  const [feedback, setFeedback] = useState("");
  const history = useQuery({
    queryKey: ["corrections", entry.participant_id],
    queryFn: () =>
      api<
        {
          id: string;
          reason: string;
          feedback: string;
          created_at: string;
          teacher_id: string;
          earned_points: string | null;
          excused: boolean;
        }[]
      >(`/grading/participants/${entry.participant_id}/corrections`),
  });
  const mutation = useMutation({
    mutationFn: () =>
      api(`/grading/participants/${entry.participant_id}/corrections`, "POST", {
        earned_points: mode === "points" ? points : null,
        excused: mode === "excused",
        reason,
        feedback,
      }),
    onSuccess: () => {
      cache.invalidateQueries();
      onClose();
    },
  });
  const invalid =
    reason.trim().length < 3 ||
    (mode === "points" &&
      (!points ||
        !Number.isFinite(Number(points)) ||
        Number(points) < 0 ||
        Number(points) > Number(entry.session.max_points) ||
        !/^\d+(\.\d{1,2})?$/.test(points)));
  return (
    <Dialog
      title="Record a grade correction"
      onClose={() => {
        if (!mutation.isPending) onClose();
      }}
    >
      <p>
        {entry.student_name} · {entry.session.title}. The original automated
        score is preserved. Every correction records your identity, timestamp,
        reason and prior effective result.
      </p>
      <Select
        label="Correction action"
        value={mode}
        onChange={(e) => setMode(e.target.value)}
      >
        <option value="points">Award corrected points / resolve missing</option>
        <option value="excused">Mark excused; exclude from totals</option>
        <option value="restore">
          Restore original automated grade / unresolved missing
        </option>
      </Select>
      {mode === "points" && (
        <Input
          label="Corrected earned points"
          type="number"
          min="0"
          max={entry.session.max_points}
          step="0.01"
          value={points}
          onChange={(e) => setPoints(e.target.value)}
        />
      )}
      <Textarea
        label="Reason (required)"
        value={reason}
        onChange={(e) => setReason(e.target.value)}
      />
      <Textarea
        label="Student feedback"
        value={feedback}
        onChange={(e) => setFeedback(e.target.value)}
      />
      <ErrorState error={mutation.error || history.error} />
      {invalid && (
        <p className="muted">
          Enter a reason and valid points within the assessment maximum.
        </p>
      )}
      <Button
        variant="primary"
        disabled={invalid || mutation.isPending}
        onClick={() => mutation.mutate()}
      >
        Record correction
      </Button>
      <h3>Correction history</h3>
      {history.data?.length ? (
        history.data.map((c) => (
          <p key={c.id}>
            {c.created_at} ·{" "}
            {c.excused ? "Excused" : (c.earned_points ?? "Original restored")} ·{" "}
            {c.reason}
            <br />
            {c.feedback}
            <small>Actor: {c.teacher_id}</small>
          </p>
        ))
      ) : (
        <p>No corrections recorded.</p>
      )}
    </Dialog>
  );
}
