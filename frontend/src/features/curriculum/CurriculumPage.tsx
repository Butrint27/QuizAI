import { useState } from "react";
import { useParams } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "../../api/client";
import { useAuth } from "../auth/context";
import {
  PageHeader,
  Card,
  Input,
  Button,
  Dialog,
  Loading,
  Empty,
  ErrorState,
  Badge,
} from "../../components/ui";
import type { Curriculum } from "./types";
type Edit = {
  title: string;
  path: string;
  method: "POST" | "PUT";
  initial?: { title: string; covered: boolean };
};
export function CurriculumPage() {
  const { id } = useParams();
  const { user } = useAuth();
  const cache = useQueryClient();
  const [edit, setEdit] = useState<Edit | null>(null);
  const [operation, setOperation] = useState<{
    path: string;
    label: string;
  } | null>(null);
  const query = useQuery({
    queryKey: ["curriculum", user?.id, id],
    queryFn: () => api<Curriculum>(`/curriculum/${id}`),
  });
  const change = useMutation({
    mutationFn: ({
      path,
      method,
      body,
    }: {
      path: string;
      method: string;
      body?: unknown;
    }) => api(path, method, body),
    onSuccess: () => {
      setEdit(null);
      setOperation(null);
      cache.invalidateQueries({ queryKey: ["curriculum"] });
    },
  });
  if (query.isLoading) return <Loading />;
  if (!query.data)
    return <ErrorState error={query.error} retry={() => query.refetch()} />;
  const d = query.data;
  return (
    <>
      <PageHeader
        title={`${d.assignment.subject_name} curriculum`}
        description={`${d.assignment.classroom_name} · ${d.assignment.academic_year} · Semester ${d.assignment.semester_number}`}
        action={
          <Button
            variant="primary"
            onClick={() =>
              setEdit({
                title: "Add chapter",
                path: `/curriculum/${id}/chapters`,
                method: "POST",
              })
            }
          >
            Add chapter
          </Button>
        }
      />
      <ErrorState error={query.error} />
      <p className="notice">
        Mark taught chapters or learning topics as covered. Only covered
        curriculum can be selected for new assessments.
      </p>
      <div className="stack">
        {d.chapters.map((c) => (
          <Card key={c.id}>
            <div className="actions between">
              <h2>
                {c.title}{" "}
                <Badge>
                  {c.is_active
                    ? c.covered
                      ? "Covered"
                      : "Not yet covered"
                    : "Archived"}
                </Badge>
              </h2>
              <div className="actions">
                <Button
                  onClick={() =>
                    setEdit({
                      title: "Edit chapter",
                      path: `/curriculum/chapters/${c.id}`,
                      method: "PUT",
                      initial: c,
                    })
                  }
                >
                  Edit chapter
                </Button>
                <Button
                  onClick={() =>
                    setOperation({
                      path: `/curriculum/chapters/${c.id}/${c.is_active ? "archive" : "restore"}`,
                      label: c.is_active
                        ? "Archive chapter"
                        : "Restore chapter",
                    })
                  }
                >
                  {c.is_active ? "Archive" : "Restore"}
                </Button>
                <Button
                  disabled={!c.is_active}
                  onClick={() =>
                    setEdit({
                      title: "Add learning topic",
                      path: `/curriculum/chapters/${c.id}/topics`,
                      method: "POST",
                    })
                  }
                >
                  Add topic
                </Button>
              </div>
            </div>
            {c.topics.map((t) => (
              <div key={t.id} className="actions between">
                <p>
                  {t.title} ·{" "}
                  {t.covered || c.covered ? "Covered" : "Not covered"}
                  {!t.is_active ? " · Archived" : ""}
                </p>
                <div className="actions">
                  <Button
                    onClick={() =>
                      setEdit({
                        title: "Edit learning topic",
                        path: `/curriculum/topics/${t.id}`,
                        method: "PUT",
                        initial: t,
                      })
                    }
                  >
                    Edit topic
                  </Button>
                  <Button
                    onClick={() =>
                      setOperation({
                        path: `/curriculum/topics/${t.id}/${t.is_active ? "archive" : "restore"}`,
                        label: t.is_active ? "Archive topic" : "Restore topic",
                      })
                    }
                  >
                    {t.is_active ? "Archive topic" : "Restore topic"}
                  </Button>
                </div>
              </div>
            ))}
          </Card>
        ))}
      </div>
      {!d.chapters.length && (
        <Empty>
          Add a chapter and the learning topics covered in your classroom.
        </Empty>
      )}
      {edit && (
        <Dialog
          title={edit.title}
          onClose={() => {
            if (!change.isPending) setEdit(null);
          }}
        >
          <ErrorState error={change.error} />
          <form
            className="stack"
            onSubmit={(e) => {
              e.preventDefault();
              const data = new FormData(e.currentTarget);
              change.mutate({
                path: edit.path,
                method: edit.method,
                body: {
                  title: data.get("title"),
                  covered: data.get("covered") === "on",
                },
              });
            }}
          >
            <Input
              label="Title"
              name="title"
              required
              maxLength={255}
              defaultValue={edit.initial?.title ?? ""}
            />
            <label className="checkbox">
              <input
                type="checkbox"
                name="covered"
                defaultChecked={edit.initial?.covered ?? false}
              />
              Covered in class
            </label>
            <Button variant="primary" disabled={change.isPending}>
              Save curriculum
            </Button>
          </form>
        </Dialog>
      )}
      {operation && (
        <Dialog
          title={operation.label + "?"}
          onClose={() => setOperation(null)}
        >
          <p>Historical assessment snapshots remain preserved.</p>
          <ErrorState error={change.error} />
          <Button
            disabled={change.isPending}
            onClick={() =>
              change.mutate({ path: operation.path, method: "POST" })
            }
          >
            Confirm {operation.label.toLowerCase()}
          </Button>
        </Dialog>
      )}
    </>
  );
}
