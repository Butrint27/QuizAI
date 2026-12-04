import { nextPosition } from "./position";
import { Link } from "react-router-dom";
import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  ErrorMessage,
  Empty,
  Loading,
  PageTitle,
} from "../../components/ui/Feedback";
import { request } from "../../lib/client";
import { useAcademics } from "../academics/hooks";
import type { Chapter, Curriculum } from "./types";
export function CurriculumPage() {
  const academics = useAcademics(),
    [selection, setSelection] = useState(""),
    cache = useQueryClient();
  const assignment =
    academics.context.data?.assignments.find((a) => a.id === selection) ??
    academics.context.data?.assignments[0];
  const curriculum = useQuery({
    queryKey: ["curriculum", assignment?.id],
    queryFn: () =>
      request<Curriculum>(
        `/curriculum?subject_id=${assignment!.subject_id}&class_id=${assignment!.class_id}`,
      ),
    enabled: !!assignment,
  });
  const change = useMutation({
    mutationFn: ({
      path,
      method = "POST",
      body,
    }: {
      path: string;
      method?: string;
      body: unknown;
    }) => request(path, method, body),
    onSuccess: () =>
      Promise.all([
        cache.invalidateQueries({ queryKey: ["curriculum"] }),
        cache.invalidateQueries({ queryKey: ["academic-management"] }),
      ]),
  });
  return (
    <>
      <PageTitle
        title="Curriculum"
        description="Define chapters and topics. Track completion separately for each class."
      />
      <ErrorMessage
        error={curriculum.error || change.error || academics.context.error}
      />
      <label>
        Teaching assignment
        <select
          value={assignment?.id ?? ""}
          onChange={(e) => setSelection(e.target.value)}
        >
          <option value="" disabled>
            Select an assignment
          </option>
          {academics.context.data?.assignments.map((a) => (
            <option value={a.id} key={a.id}>
              {academics.classes.data?.find((c) => c.id === a.class_id)?.name} ·{" "}
              {
                academics.subjects.data?.find((s) => s.id === a.subject_id)
                  ?.name
              }
              {a.academic_year_name ? ` · ${a.academic_year_name}` : ""}
              {a.semester_name ? ` · ${a.semester_name}` : ""}
            </option>
          ))}
        </select>
      </label>
      {!assignment ? (
        <Empty>
          <p>
            No teaching assignments yet. Create one to configure your
            curriculum.
          </p>
          <Link className="primary" to="/academics/assignments">
            Create teaching assignment
          </Link>
        </Empty>
      ) : (
        <>
          <form
            className="panel inline-form"
            onSubmit={(e) => {
              e.preventDefault();
              const form = e.currentTarget;
              const f = new FormData(form);
              change.mutate(
                {
                  path: "/curriculum/chapters",
                  body: {
                    subject_id: assignment.subject_id,
                    title: f.get("title"),
                    position: Number(f.get("position")),
                  },
                },
                { onSuccess: () => form.reset() },
              );
            }}
          >
            <label>
              New chapter
              <input
                name="title"
                required
                maxLength={255}
                placeholder="e.g. World War II"
              />
            </label>
            <label>
              Display position
              <input
                name="position"
                type="number"
                min="0"
                required
                defaultValue={nextPosition(curriculum.data?.chapters ?? [])}
              />
            </label>
            <button className="primary" disabled={change.isPending}>
              Add chapter
            </button>
          </form>
          {curriculum.isLoading ? (
            <Loading />
          ) : (
            curriculum.data?.chapters.map((chapter) => (
              <ChapterCard
                key={chapter.id}
                chapter={chapter}
                completed={(topic: string | null) =>
                  curriculum.data!.progress.some(
                    (p) =>
                      p.chapter_id === chapter.id &&
                      p.topic_id === topic &&
                      p.is_completed,
                  )
                }
                busy={change.isPending}
                onChange={(path, method, body, onSuccess) =>
                  change.mutate({ path, method, body }, { onSuccess })
                }
                classId={assignment.class_id}
                subjectId={assignment.subject_id}
              />
            ))
          )}
        </>
      )}
    </>
  );
}
function ChapterCard({
  chapter,
  completed,
  busy,
  onChange,
  classId,
  subjectId,
}: {
  chapter: Chapter;
  completed: (topic: string | null) => boolean;
  busy: boolean;
  onChange: (
    path: string,
    method: string,
    body: unknown,
    onSuccess?: () => void,
  ) => void;
  classId: string;
  subjectId: string;
}) {
  return (
    <article className="panel chapter">
      <div className="section-heading">
        <h2>{chapter.title}</h2>
        <label className="checkbox">
          <input
            type="checkbox"
            checked={completed(null)}
            disabled={busy}
            onChange={(e) =>
              onChange("/curriculum/progress", "PUT", {
                class_id: classId,
                chapter_id: chapter.id,
                is_completed: e.target.checked,
              })
            }
          />
          Chapter completed
        </label>
      </div>
      <details>
        <summary>Edit chapter</summary>
        <form
          className="inline-form"
          onSubmit={(e) => {
            e.preventDefault();
            const f = new FormData(e.currentTarget);
            onChange(`/curriculum/chapters/${chapter.id}`, "PUT", {
              subject_id: subjectId,
              title: f.get("title"),
              position: Number(f.get("position")),
              description: f.get("description"),
            });
          }}
        >
          <label>
            Title
            <input name="title" defaultValue={chapter.title} required />
          </label>
          <label>
            Position
            <input
              name="position"
              type="number"
              min="0"
              defaultValue={chapter.position}
            />
          </label>
          <label>
            Description
            <input
              name="description"
              defaultValue={chapter.description ?? ""}
            />
          </label>
          <button disabled={busy}>Save chapter</button>
        </form>
      </details>
      {chapter.topics.map((topic) => (
        <div className="topic" key={topic.id}>
          <label className="checkbox">
            <input
              type="checkbox"
              checked={completed(topic.id)}
              disabled={busy}
              onChange={(e) =>
                onChange("/curriculum/progress", "PUT", {
                  class_id: classId,
                  chapter_id: chapter.id,
                  topic_id: topic.id,
                  is_completed: e.target.checked,
                })
              }
            />
            {topic.title}
          </label>
          <details>
            <summary>Edit topic</summary>
            <form
              className="inline-form"
              onSubmit={(e) => {
                e.preventDefault();
                const f = new FormData(e.currentTarget);
                onChange(`/curriculum/topics/${topic.id}`, "PUT", {
                  title: f.get("title"),
                  description: f.get("description"),
                  position: Number(f.get("position")),
                });
              }}
            >
              <label>
                Title
                <input name="title" defaultValue={topic.title} required />
              </label>
              <label>
                Description
                <input
                  name="description"
                  defaultValue={topic.description ?? ""}
                />
              </label>
              <label>
                Position
                <input
                  name="position"
                  type="number"
                  min="0"
                  defaultValue={topic.position}
                />
              </label>
              <button disabled={busy}>Save topic</button>
            </form>
          </details>
        </div>
      ))}
      <form
        className="inline-form"
        onSubmit={(e) => {
          e.preventDefault();
          const form = e.currentTarget;
          const f = new FormData(form);
          onChange(
            `/curriculum/chapters/${chapter.id}/topics`,
            "POST",
            {
              title: f.get("title"),
              position: Number(f.get("position")),
            },
            () => form.reset(),
          );
        }}
      >
        <label>
          New learning topic
          <input name="title" required maxLength={255} />
        </label>
        <label>
          Position
          <input
            name="position"
            type="number"
            min="0"
            required
            defaultValue={nextPosition(chapter.topics)}
          />
        </label>
        <button disabled={busy}>Add topic</button>
      </form>
    </article>
  );
}
