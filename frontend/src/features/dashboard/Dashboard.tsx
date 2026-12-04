import { useNavigate } from "react-router-dom";
import { useMutation, useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { api } from "../../api/client";
import { useAuth } from "../auth/context";
import {
  PageHeader,
  Card,
  Button,
  Loading,
  Empty,
  ErrorState,
} from "../../components/ui";
import { StudentSessionCard } from "../assessments/StudentSessions";
import { useStudentWorkspace } from "./hooks";
export function Dashboard() {
  const { user } = useAuth();
  return user?.role === "teacher" ? <TeacherDashboard /> : <StudentDashboard />;
}
function TeacherDashboard() {
  const { user } = useAuth();
  const query = useQuery({
    queryKey: ["teacher-dashboard", user?.id],
    queryFn: () =>
      api<{
        classroom_count: number;
        student_count: number;
        pending_enrollments: number;
        active_count: number;
        active_sessions: {
          id: string;
          quiz_id: string;
          title: string;
          classroom: string;
          subject: string;
          closes_at: string;
        }[];
        recent_submissions: {
          attempt_id: string;
          student: string;
          title: string;
          letter_grade: string;
          percentage: string | null;
        }[];
      }>("/teacher/dashboard"),
    refetchInterval: 5000,
    refetchIntervalInBackground: false,
  });
  if (query.isLoading) return <Loading />;
  if (!query.data)
    return <ErrorState error={query.error} retry={() => query.refetch()} />;
  const d = query.data;
  return (
    <>
      <PageHeader
        title={`Welcome, ${user?.first_name}`}
        description="Your classrooms, active assessments and recent progress"
        action={
          <Link to="/quizzes/new">
            <Button variant="primary">Create assessment</Button>
          </Link>
        }
      />
      <ErrorState error={query.error} />
      <div className="cards">
        {[
          ["Classrooms", d.classroom_count],
          ["Students", d.student_count],
          ["Active assessments", d.active_count],
          ["Pending requests", d.pending_enrollments],
        ].map(([name, value]) => (
          <Card key={name}>
            <h2>{name}</h2>
            <strong style={{ fontSize: 28 }}>{value}</strong>
          </Card>
        ))}
      </div>
      <div className="stack" style={{ marginTop: 24 }}>
        <Card>
          <h2>Get your classroom ready</h2>
          <p>
            Select a shared year, classroom and subject. Owners approve incoming
            students and teaching requests.
          </p>
          <div className="actions">
            <Link to="/settings/academics">Academic setup</Link>
            <Link to="/classrooms">Classrooms</Link>
            <Link to="/students">Enrollment requests</Link>
          </div>
        </Card>
        <Card>
          <h2>Active assessments</h2>
          {d.active_sessions.length ? (
            d.active_sessions.map((s) => (
              <p key={s.id}>
                <Link to={`/sessions/${s.id}`}>{s.title}</Link> · {s.classroom}{" "}
                · {s.subject}
              </p>
            ))
          ) : (
            <p>No assessments are currently open.</p>
          )}
        </Card>
        <Card>
          <h2>Recent submissions</h2>
          {d.recent_submissions.length ? (
            d.recent_submissions.map((s) => (
              <p key={s.attempt_id}>
                <Link
                  to={
                    s.attempt_id
                      ? `/attempts/${s.attempt_id}/results`
                      : "/grades"
                  }
                >
                  {s.student} · {s.title}
                </Link>{" "}
                · {s.letter_grade} ·{" "}
                {s.percentage !== null
                  ? `${Number(s.percentage).toFixed(2)}%`
                  : ""}
              </p>
            ))
          ) : (
            <p>No submissions yet.</p>
          )}
        </Card>
      </div>
    </>
  );
}
export function StudentDashboard() {
  const { user } = useAuth();
  const navigate = useNavigate();
  const query = useStudentWorkspace();
  const enter = useMutation({
    mutationFn: (id: string) =>
      api<{ id: string }>(`/student/sessions/${id}/attempts`, "POST"),
    onSuccess: (a) => navigate(`/attempts/${a.id}`),
  });
  if (query.isLoading) return <Loading />;
  if (!query.data)
    return <ErrorState error={query.error} retry={() => query.refetch()} />;
  const d = query.data;
  const approved = d.memberships.filter((e) => e.status === "approved");
  const pending = d.memberships.filter((e) => e.status === "pending");
  return (
    <>
      <PageHeader
        title={`Welcome, ${user?.first_name}`}
        description="Your classroom and learning progress"
      />
      <ErrorState error={query.error || enter.error} />
      <section aria-label="Available assessments">
        <h2>Available assessments</h2>
        {d.sessions.some((s) => s.can_enter || s.can_resume) ? (
          <div className="cards">
            {d.sessions
              .filter((s) => s.can_enter || s.can_resume)
              .map((s) => (
                <StudentSessionCard
                  key={s.id}
                  session={s}
                  busy={enter.isPending}
                  onEnter={() => enter.mutate(s.id)}
                />
              ))}
          </div>
        ) : (
          <Empty>
            {approved.length
              ? "No assessments are currently open for you."
              : "Classroom approval is required before participation."}
          </Empty>
        )}
      </section>
      <Card>
        <h2>My classroom</h2>
        {approved.length ? (
          approved.map((e) => (
            <p key={e.id}>
              {e.classroom_name} · Grade {e.grade_level} · {e.academic_year}
            </p>
          ))
        ) : (
          <p>You do not have an approved classroom yet.</p>
        )}
        {pending.map((e) => (
          <p role="status" className="notice" key={e.id}>
            {e.kind === "transfer" ? "Transfer request" : "Enrollment"} for{" "}
            {e.classroom_name} · {e.academic_year} is pending classroom owner
            approval.
          </p>
        ))}
        {!approved.length && (
          <Link to="/profile">Review classroom requests</Link>
        )}
      </Card>
      <div className="cards" style={{ marginTop: 24 }}>
        <Card>
          <h2>Classrooms</h2>
          <strong>{d.classroom_count}</strong>
        </Card>
        <Card>
          <h2>Assigned subjects</h2>
          <strong>{d.subject_count}</strong>
        </Card>
        <Card>
          <h2>Available now</h2>
          <strong>{d.available_count}</strong>
        </Card>
      </div>
      <Card>
        <h2>My subjects</h2>
        {d.subjects.length ? (
          d.subjects.map((s) => (
            <p key={s.assignment_id}>
              {s.name} · {s.teacher} · {s.classroom}
            </p>
          ))
        ) : (
          <p>
            Subjects appear automatically after classroom and teaching
            approvals.
          </p>
        )}
      </Card>
      <Card>
        <h2>Upcoming assessments</h2>
        {d.sessions.some((s) => s.group === "upcoming") ? (
          d.sessions
            .filter((s) => s.group === "upcoming")
            .slice(0, 5)
            .map((s) => (
              <p key={s.id}>
                {s.title} · {s.subject_name}
              </p>
            ))
        ) : (
          <p>No upcoming assessments.</p>
        )}
      </Card>
      <Card>
        <h2>Recent grades</h2>
        {d.sessions.some((s) => s.grade) ? (
          d.sessions
            .filter((s) => s.grade)
            .slice(0, 5)
            .map((s) => (
              <p key={s.id}>
                <Link
                  to={
                    s.attempt_id
                      ? `/attempts/${s.attempt_id}/results`
                      : "/grades"
                  }
                >
                  {s.title}
                </Link>{" "}
                · {s.grade?.letter_grade} · {s.grade?.earned_points}/
                {s.grade?.max_points}
              </p>
            ))
        ) : (
          <p>No completed grades yet.</p>
        )}
      </Card>
    </>
  );
}
export function StudentSubjects() {
  const query = useStudentWorkspace();
  if (query.isLoading) return <Loading />;
  if (!query.data)
    return <ErrorState error={query.error} retry={() => query.refetch()} />;
  return (
    <>
      <PageHeader
        title="My subjects"
        description="Subjects and teachers inherited from your approved classroom"
      />
      <ErrorState error={query.error} />
      <div className="cards">
        {query.data.subjects.map((s) => (
          <Card key={s.assignment_id}>
            <h2>{s.name}</h2>
            <p>{s.teacher}</p>
            <p>
              {s.classroom} · {s.academic_year}
            </p>
            <Link to={`/quizzes?subject=${s.subject_id}`}>
              View assessments
            </Link>
          </Card>
        ))}
      </div>
      {!query.data.subjects.length && (
        <Empty>
          No subjects are available until your classroom enrollment is approved.
        </Empty>
      )}
    </>
  );
}
