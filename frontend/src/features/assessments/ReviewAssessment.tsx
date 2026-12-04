import { useRef, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "../../api/client";
import { useAuth } from "../auth/context";
import {
  Card,
  PageHeader,
  Loading,
  ErrorState,
  Button,
  Dialog,
  Badge,
} from "../../components/ui";
import { ResourceForm } from "../../components/ui/ResourceForm";
import { GenerationPanel } from "./GenerationPanel";
import { QuestionEditor } from "./QuestionEditor";
import { ScheduleForm } from "./ScheduleForm";
import type { Question, QuizDetail, Scale, Session } from "./types";
export function ReviewAssessment() {
  const { id } = useParams();
  const { user } = useAuth();
  const cache = useQueryClient();
  const navigate = useNavigate();
  const [editor, setEditor] = useState<Question | "new" | null>(null);
  const [publishing, setPublishing] = useState(false);
  const [editing, setEditing] = useState(false);
  const [confirmation, setConfirmation] = useState<"delete" | "archive" | null>(
    null,
  );
  const key = useRef(crypto.randomUUID());
  const query = useQuery({
    queryKey: ["quiz", user?.id, id],
    queryFn: () => api<QuizDetail>(`/quizzes/${id}`),
    refetchInterval: 5000,
    refetchIntervalInBackground: false,
  });
  const scales = useQuery({
    queryKey: ["scales", user?.id],
    queryFn: () => api<Scale[]>("/grading/scales"),
  });
  const refresh = () => {
    cache.invalidateQueries({ queryKey: ["quiz"] });
    cache.invalidateQueries({ queryKey: ["quizzes"] });
  };
  const action = useMutation({
    mutationFn: ({
      path,
      method = "POST",
      body,
    }: {
      path: string;
      method?: string;
      body?: unknown;
    }) => api(path, method, body),
    onSuccess: (_data, variables) => {
      refresh();
      setConfirmation(null);
      if (variables.method === "DELETE" && variables.path === `/quizzes/${id}`)
        navigate("/quizzes");
    },
  });
  const duplicate = useMutation({
    mutationFn: () => api<{ id: string }>(`/quizzes/${id}/duplicate`, "POST"),
    onSuccess: (copy) => {
      refresh();
      navigate(`/quizzes/${copy.id}`);
    },
  });
  const publish = useMutation({
    mutationFn: (body: unknown) =>
      api<Session>(`/quizzes/${id}/publish`, "POST", body),
    onSuccess: (s) => {
      cache.invalidateQueries({ queryKey: ["quizzes"] });
      navigate(`/sessions/${s.id}`);
    },
  });
  if (query.isLoading) return <Loading />;
  if (!query.data)
    return <ErrorState error={query.error} retry={() => query.refetch()} />;
  const q = query.data;
  const locked = q.content_locked || q.status === "archived";
  const busy = action.isPending || publish.isPending || duplicate.isPending;
  const move = (questionId: string, change: number) => {
    const ids = q.questions.map((q) => q.id);
    const i = ids.indexOf(questionId);
    const j = i + change;
    if (j < 0 || j >= ids.length) return;
    [ids[i], ids[j]] = [ids[j], ids[i]];
    action.mutate({
      path: `/quizzes/${id}/order`,
      method: "PUT",
      body: { question_ids: ids },
    });
  };
  return (
    <>
      <PageHeader
        title={q.title}
        description={`${q.classroom_name} · ${q.subject_name} · ${q.question_count} questions · ${q.max_points} points`}
      />
      <ErrorState error={query.error || action.error || duplicate.error} />
      <div className="actions" style={{ marginBottom: 24 }}>
        {!locked && (
          <>
            <Button variant="primary" onClick={() => setEditor("new")}>
              Add question manually
            </Button>
            <Button onClick={() => setEditing(true)}>Edit configuration</Button>
            <Button
              disabled={busy || q.questions.length !== q.question_count}
              onClick={() => action.mutate({ path: `/quizzes/${id}/approve` })}
            >
              Approve reviewed question set
            </Button>
          </>
        )}
        <Button disabled={busy} onClick={() => duplicate.mutate()}>
          Duplicate as draft
        </Button>
        {!q.sessions.length ? (
          <Button variant="danger" onClick={() => setConfirmation("delete")}>
            Delete draft
          </Button>
        ) : (
          <Button onClick={() => setConfirmation("archive")}>
            Archive assessment
          </Button>
        )}
      </div>
      <GenerationPanel quizId={q.id} locked={locked} />
      <Card>
        <h2>Question creation & review</h2>
        <p className="muted">
          Review the wording, four options, answer key and explanation. Approved
          content is frozen when published; duplicate the assessment to change
          published questions.
        </p>
        {!q.questions.length && (
          <p>
            No questions yet. Add questions manually or generate them locally,
            then review and approve.
          </p>
        )}
      </Card>
      <div className="stack" style={{ marginTop: 24 }}>
        {q.questions.map((question, index) => (
          <Card key={question.id}>
            <div className="actions between">
              <h2>Question {index + 1}</h2>
              <Badge tone={question.approved ? "success" : "warning"}>
                {question.approved ? "Approved" : "Review required"}
              </Badge>
            </div>
            <h3>{question.text}</h3>
            <ul>
              {question.options.map((o) => (
                <li key={o.id}>
                  <strong>{o.id}.</strong> {o.text}
                  {o.id === question.correct_option ? " — Correct answer" : ""}
                </li>
              ))}
            </ul>
            <p>{question.explanation}</p>
            {!locked && (
              <div className="actions">
                <Button onClick={() => setEditor(question)}>
                  Edit question {index + 1}
                </Button>
                <GenerationPanel
                  quizId={q.id}
                  questionId={question.id}
                  locked={locked}
                />
                <Button
                  disabled={index === 0 || busy}
                  onClick={() => move(question.id, -1)}
                >
                  Move up
                </Button>
                <Button
                  disabled={index === q.questions.length - 1 || busy}
                  onClick={() => move(question.id, 1)}
                >
                  Move down
                </Button>
                <Button
                  variant="danger"
                  disabled={busy}
                  onClick={() => {
                    if (window.confirm("Delete this draft question?"))
                      action.mutate({
                        path: `/quizzes/${id}/questions/${question.id}`,
                        method: "DELETE",
                      });
                  }}
                >
                  Remove question
                </Button>
              </div>
            )}
          </Card>
        ))}
      </div>
      {!q.sessions.length && (
        <Card>
          <h2>Publish when ready</h2>
          <p>
            {q.eligible_count} approved eligible students. Individual grades
            release immediately after submission.
          </p>
          <Button
            variant="primary"
            disabled={
              q.questions.length !== q.question_count ||
              q.questions.some((q) => !q.approved) ||
              !q.eligible_count ||
              busy
            }
            onClick={() => setPublishing(true)}
          >
            Review & publish
          </Button>
          {(q.questions.length !== q.question_count ||
            q.questions.some((q) => !q.approved) ||
            !q.eligible_count) && (
            <p role="status">
              Create and approve all {q.question_count} questions and ensure
              students have approved classroom enrollment.
            </p>
          )}
        </Card>
      )}
      {q.sessions.length > 0 && (
        <Card>
          <h2>Assessment sessions</h2>
          {q.sessions.map((s) => (
            <p key={s.id}>
              <Link to={`/sessions/${s.id}`}>
                {s.status} ·{" "}
                {s.counts_for_credit
                  ? "Graded"
                  : "Practice / excluded from gradebook"}
              </Link>
            </p>
          ))}
        </Card>
      )}
      {editor && (
        <QuestionEditor
          quizId={q.id}
          scope={q.scope}
          question={editor === "new" ? undefined : editor}
          onClose={() => setEditor(null)}
          onSaved={refresh}
        />
      )}
      {publishing && (
        <Dialog
          title="Confirm classroom publication"
          onClose={() => {
            if (!publish.isPending) setPublishing(false);
          }}
        >
          <ErrorState error={publish.error} />
          <ScheduleForm
            duration={q.duration_minutes}
            timezone={q.timezone}
            serverNow={q.server_now}
            busy={publish.isPending}
            summary={{
              title: q.title,
              classroom: q.classroom_name,
              subject: q.subject_name,
              questions: q.question_count,
              points: q.max_points,
              eligible: q.eligible_count,
            }}
            onConfirm={(body) =>
              publish.mutate({ ...body, request_id: key.current })
            }
          />
        </Dialog>
      )}
      {editing && (
        <ResourceForm
          title="Edit assessment configuration"
          path={`/quizzes/${q.id}`}
          method="PUT"
          onClose={() => setEditing(false)}
          onSuccess={refresh}
          fields={[
            { name: "title", label: "Assessment title", value: q.title },
            {
              name: "description",
              label: "Description",
              value: q.description,
              optional: true,
            },
            {
              name: "assessment_type",
              label: "Assessment type",
              type: "select",
              value: q.assessment_type,
              options: ["practice", "quiz", "test", "midterm", "final"].map(
                (value) => ({ value, label: value }),
              ),
            },
            {
              name: "difficulty",
              label: "Difficulty",
              type: "select",
              value: q.difficulty,
              options: ["easy", "medium", "hard", "mixed"].map((value) => ({
                value,
                label: value,
              })),
            },
            {
              name: "question_count",
              label: "Number of questions",
              type: "number",
              min: 1,
              max: 30,
              value: String(q.question_count),
            },
            {
              name: "max_points",
              label: "Maximum points",
              type: "number",
              min: 0.01,
              max: 10000,
              step: 0.01,
              value: q.max_points,
            },
            {
              name: "duration_minutes",
              label: "Duration (minutes)",
              type: "number",
              min: 1,
              max: 1440,
              value: String(q.duration_minutes),
            },
            {
              name: "grading_scale_id",
              label: "Grading scale",
              type: "select",
              value: q.grading_scale_id,
              options: scales.data
                ?.filter((s) => s.is_active)
                .map((s) => ({ value: s.id, label: s.name })),
            },
          ]}
        />
      )}
      {confirmation && (
        <Dialog
          title={
            confirmation === "delete"
              ? "Delete unpublished draft?"
              : "Archive assessment?"
          }
          onClose={() => setConfirmation(null)}
        >
          <p>
            {confirmation === "delete"
              ? "The unpublished questions and generation jobs will be removed."
              : "Historical sessions, answers and grades are retained."}
          </p>
          <ErrorState error={action.error} />
          <Button
            variant="danger"
            disabled={busy}
            onClick={() =>
              action.mutate({
                path: `/quizzes/${id}${confirmation === "archive" ? "/archive" : ""}`,
                method: confirmation === "delete" ? "DELETE" : "POST",
              })
            }
          >
            Confirm {confirmation}
          </Button>
        </Dialog>
      )}
    </>
  );
}
