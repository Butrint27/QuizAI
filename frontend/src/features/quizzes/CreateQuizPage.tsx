import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useMutation, useQuery } from "@tanstack/react-query";
import { Sparkles } from "lucide-react";
import { ErrorMessage, Empty, PageTitle } from "../../components/ui/Feedback";
import { request } from "../../lib/client";
import { useAcademics } from "../academics/hooks";
import type { Curriculum } from "../curriculum/types";
export function CreateQuizPage() {
  const academics = useAcademics(),
    navigate = useNavigate(),
    [selected, setSelected] = useState(""),
    [chapters, setChapters] = useState<string[]>([]),
    [topics, setTopics] = useState<string[]>([]);
  const assignment =
    academics.context.data?.assignments.find((a) => a.id === selected) ??
    academics.context.data?.assignments[0];
  const curriculum = useQuery({
    queryKey: ["curriculum", assignment?.id],
    queryFn: () =>
      request<Curriculum>(
        `/curriculum?subject_id=${assignment!.subject_id}&class_id=${assignment!.class_id}`,
      ),
    enabled: !!assignment,
  });
  const create = useMutation({
    mutationFn: (body: unknown) =>
      request<{ id: string }>("/quizzes", "POST", body),
    onSuccess: (q) => navigate(`/quizzes/${q.id}`),
  });
  function toggle(value: string, values: string[], set: (v: string[]) => void) {
    set(
      values.includes(value)
        ? values.filter((v) => v !== value)
        : [...values, value],
    );
  }
  return (
    <>
      <PageTitle
        title="Create an AI quiz"
        description="Start with completed curriculum. You’ll review every generated question before publishing."
      />
      <ErrorMessage
        error={create.error || curriculum.error || academics.context.error}
      />
      {!assignment ? (
        <Empty>
          <p>
            No teaching assignments yet. Create your first teaching assignment
            to begin configuring curriculum and assessments.
          </p>
          <Link className="primary" to="/academics/assignments">
            Create teaching assignment
          </Link>
        </Empty>
      ) : (
        <form
          className="quiz-creation"
          onSubmit={(e) => {
            e.preventDefault();
            const f = new FormData(e.currentTarget);
            create.mutate({
              assignment_id: assignment.id,
              title: f.get("title"),
              question_count: Number(f.get("count")),
              difficulty: f.get("difficulty"),
              language: f.get("language"),
              max_points: f.get("points"),
              chapter_ids: [
                ...new Set([
                  ...chapters,
                  ...(curriculum.data?.chapters
                    .filter((c) => c.topics.some((t) => topics.includes(t.id)))
                    .map((c) => c.id) ?? []),
                ]),
              ],
              topic_ids: topics,
            });
          }}
        >
          <div className="panel">
            <label>
              Assessment title
              <input
                name="title"
                required
                maxLength={255}
                placeholder="e.g. World War I & II"
              />
            </label>
            <label>
              Class & subject
              <select
                value={assignment.id}
                onChange={(e) => {
                  setSelected(e.target.value);
                  setChapters([]);
                  setTopics([]);
                }}
              >
                {academics.context.data?.assignments.map((a) => (
                  <option value={a.id} key={a.id}>
                    {
                      academics.classes.data?.find((c) => c.id === a.class_id)
                        ?.name
                    }{" "}
                    ·{" "}
                    {
                      academics.subjects.data?.find(
                        (s) => s.id === a.subject_id,
                      )?.name
                    }{a.academic_year_name ? ` · ${a.academic_year_name}` : ""}{a.semester_name ? ` · ${a.semester_name}` : ""}
                  </option>
                ))}
              </select>
            </label>
            <h2 className="subheading">Chapters & learning topics</h2>
            <p className="muted">
              Only completed chapters or topics can be selected for this class.
            </p>
            {!curriculum.data?.chapters.length ? (
              <Empty>
                <p>
                  Add curriculum and mark topics completed to create an
                  assessment.
                </p>
                <Link className="secondary" to="/curriculum">
                  Configure curriculum
                </Link>
              </Empty>
            ) : (
              curriculum.data.chapters.map((c) => {
                const complete = curriculum.data!.progress.some(
                  (p) =>
                    p.chapter_id === c.id &&
                    p.topic_id === null &&
                    p.is_completed,
                );
                return (
                  <div className="scope" key={c.id}>
                    <label className="checkbox">
                      <input
                        type="checkbox"
                        checked={chapters.includes(c.id)}
                        disabled={!complete}
                        onChange={() => toggle(c.id, chapters, setChapters)}
                      />
                      {c.title}
                      {!complete && (
                        <small>Individual completed topics only</small>
                      )}
                    </label>
                    {c.topics.map((t) => {
                      const allowed =
                        complete ||
                        curriculum.data!.progress.some(
                          (p) => p.topic_id === t.id && p.is_completed,
                        );
                      return (
                        <label className="checkbox indented" key={t.id}>
                          <input
                            type="checkbox"
                            disabled={!allowed}
                            checked={topics.includes(t.id)}
                            onChange={() => {
                              toggle(t.id, topics, setTopics);
                            }}
                          />
                          {t.title}
                        </label>
                      );
                    })}
                  </div>
                );
              })
            )}
          </div>
          <div className="panel">
            <div className="icon">
              <Sparkles />
            </div>
            <h2 className="subheading">Quiz settings</h2>
            <label>
              Number of questions
              <input
                name="count"
                type="number"
                min="1"
                max="30"
                required
                defaultValue="10"
              />
            </label>
            <label>
              Difficulty
              <select name="difficulty">
                <option value="mixed">Mixed</option>
                <option value="easy">Easy</option>
                <option value="medium">Medium</option>
                <option value="hard">Hard</option>
              </select>
            </label>
            <label>
              Language
              <select name="language">
                <option value="en">English</option>
              </select>
            </label>
            <label>
              Maximum points
              <input
                name="points"
                type="number"
                min="0.01"
                max="10000"
                step="0.01"
                required
                defaultValue="10"
              />
            </label>
            <p className="muted">
              Scheduling follows generation and teacher review. Points never
              change official school grades.
            </p>
            <button
              className="primary full"
              disabled={
                create.isPending ||
                (chapters.length === 0 && topics.length === 0)
              }
            >
              {create.isPending ? "Creating…" : "Create draft"}
            </button>
          </div>
        </form>
      )}
    </>
  );
}
