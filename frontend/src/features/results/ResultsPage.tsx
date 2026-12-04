import { formatDate } from "../../lib/dates";
import { Link, useSearchParams } from "react-router-dom";
import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  ResponsiveContainer,
} from "recharts";
import { Download } from "lucide-react";
import {
  ErrorMessage,
  Empty,
  Loading,
  PageTitle,
} from "../../components/ui/Feedback";
import { useAuth } from "../../context/auth";
import { downloadResults, request } from "../../lib/client";
import { useAcademics } from "../academics/hooks";
type Row = {
  id: string;
  quiz_id: string;
  student: string;
  assessment: string;
  correct_count: number;
  incorrect_count: number;
  unanswered_count: number;
  total_questions: number;
  accuracy: string;
  earned_points: string;
  max_points: string;
  closed_at: string;
  rank?: number;
};
export function ResultsPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const studentId = searchParams.get("student_id") ?? "";
  const { user } = useAuth(),
    academic = useAcademics(),
    [classId, setClassId] = useState(""),
    [subjectId, setSubjectId] = useState(""),
    [sort, setSort] = useState("date"),
    [offset, setOffset] = useState(0),
    [error, setError] = useState<unknown>(null),
    [exporting, setExporting] = useState(false);
  const filters = new URLSearchParams();
  if (studentId) filters.set("student_id", studentId);
  if (classId) filters.set("class_id", classId);
  if (subjectId) filters.set("subject_id", subjectId);
  const query = `?${filters}`;
  const results = useQuery({
    queryKey: ["results", classId, subjectId, studentId, sort, offset],
    queryFn: () =>
      request<Row[]>(
        `/results${query}&sort=${sort}&offset=${offset}&limit=100`,
      ),
  });
  const summary = useQuery({
    queryKey: ["results-summary", classId, subjectId, studentId],
    queryFn: () =>
      request<{
        assessments: number;
        earned_points: string;
        max_points: string;
      }>(`/results/summary${query}`),
  });
  const exportCsv = async () => {
    setExporting(true);
    setError(null);
    try {
      await downloadResults(query);
    } catch (err) {
      setError(err);
    } finally {
      setExporting(false);
    }
  };
  const chart = results.data?.slice(0, 10).map((r) => ({
    name: r.assessment,
    points: Number(r.earned_points),
    maximum: Number(r.max_points),
  }));
  return (
    <>
      <PageTitle
        title={
          user?.role === "teacher"
            ? "Assessment results"
            : "My academic history"
        }
        description="Released results only. Earned points are separate from official school grades."
        action={
          user?.role === "teacher" ? (
            <button onClick={exportCsv} disabled={exporting}>
              <Download size={16} />
              {exporting ? "Exporting…" : "Export CSV"}
            </button>
          ) : undefined
        }
      />
      {studentId && (
        <p className="notice">
          Showing this student's released academic results.{" "}
          <button onClick={() => setSearchParams({})}>
            Show all authorized students
          </button>
        </p>
      )}
      <ErrorMessage error={results.error || summary.error || error} />
      <div className="panel inline-form filters">
        <label>
          Class
          <select
            value={classId}
            onChange={(e) => {
              setClassId(e.target.value);
              setOffset(0);
            }}
          >
            <option value="">All your classes</option>
            {academic.classes.data?.map((c) => (
              <option key={c.id} value={c.id}>
                {c.name}
              </option>
            ))}
          </select>
        </label>
        <label>
          Subject
          <select
            value={subjectId}
            onChange={(e) => {
              setSubjectId(e.target.value);
              setOffset(0);
            }}
          >
            <option value="">All your subjects</option>
            {academic.subjects.data?.map((s) => (
              <option key={s.id} value={s.id}>
                {s.name}
              </option>
            ))}
          </select>
        </label>
        <label>
          Sort by
          <select
            value={sort}
            onChange={(e) => {
              setSort(e.target.value);
              setOffset(0);
            }}
          >
            <option value="date">Assessment date</option>
            <option value="highest">Highest accuracy</option>
            <option value="lowest">Lowest accuracy</option>
            <option value="points">Earned points</option>
            <option value="name">Student name</option>
          </select>
        </label>
      </div>
      <div className="cards stats">
        <article className="card">
          <h2>Released records</h2>
          <strong>{summary.data?.assessments ?? "—"}</strong>
        </article>
        <article className="card">
          <h2>Accumulated points</h2>
          <strong>{summary.data?.earned_points ?? "—"}</strong>
          <p>
            {user?.role === "teacher"
              ? "Across students in this filter"
              : "Your earned assessment points"}
          </p>
        </article>
        <article className="card">
          <h2>Available points</h2>
          <strong>{summary.data?.max_points ?? "—"}</strong>
        </article>
      </div>
      {results.isLoading ? (
        <Loading />
      ) : !results.data?.length ? (
        <Empty>
          No released results match these filters. Scores remain hidden until
          the assessment closes and the finalization worker completes.
          {user?.role === "teacher" && (
            <div className="actions">
              <Link className="secondary" to="/quizzes">
                View my quizzes
              </Link>
              <Link className="secondary" to="/academics/assignments">
                Configure teaching assignments
              </Link>
            </div>
          )}
        </Empty>
      ) : (
        <>
          <div
            className="table-wrap"
            role="region"
            aria-label="Released results"
            tabIndex={0}
          >
            <table>
              <thead>
                <tr>
                  {user?.role === "teacher" && <th>Student</th>}
                  <th>Assessment</th>
                  <th>Points</th>
                  <th>Correct</th>
                  <th>Accuracy</th>
                  <th>Closed</th>
                </tr>
              </thead>
              <tbody>
                {results.data.map((r) => (
                  <tr key={r.id}>
                    {user?.role === "teacher" && <td>{r.student}</td>}
                    <td>{r.assessment}</td>
                    <td>
                      <b>
                        {r.earned_points} / {r.max_points}
                      </b>
                    </td>
                    <td>
                      {r.correct_count} / {r.total_questions}
                      <small>{r.unanswered_count} unanswered</small>
                    </td>
                    <td>
                      <span className="status-badge success">
                        {r.accuracy}%
                      </span>
                    </td>
                    <td>{formatDate(r.closed_at)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <div className="actions">
            <button
              disabled={offset === 0}
              onClick={() => setOffset(Math.max(0, offset - 100))}
            >
              Previous page
            </button>
            <button
              disabled={results.data.length < 100}
              onClick={() => setOffset(offset + 100)}
            >
              Next page
            </button>
          </div>
          {user?.role === "student" && (
            <div className="panel">
              <h2>Recent earned points</h2>
              <p className="muted">
                Up to ten records on this page. Assessment maxima may differ.
              </p>
              <div style={{ width: "100%", height: 260 }}>
                <ResponsiveContainer>
                  <BarChart data={chart}>
                    <XAxis dataKey="name" hide />
                    <YAxis />
                    <Tooltip />
                    <Bar dataKey="points" fill="#6366F1" name="Earned points" />
                    <Bar
                      dataKey="maximum"
                      fill="#ddd6fe"
                      name="Maximum points"
                    />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>
          )}
        </>
      )}
    </>
  );
}
