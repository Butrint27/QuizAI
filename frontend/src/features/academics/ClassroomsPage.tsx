import { useState } from "react";
import { Link } from "react-router-dom";
import { useCatalog } from "./hooks";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { api } from "../../api/client";
import {
  Button,
  PageHeader,
  Card,
  Empty,
  Loading,
  ErrorState,
  Dialog,
} from "../../components/ui";
import { ResourceForm } from "../../components/ui/ResourceForm";
import type { Field } from "../../components/ui/ResourceForm";
export function ClassroomsPage() {
  const query = useCatalog();
  const cache = useQueryClient();
  const [editor, setEditor] = useState<{
    title: string;
    path: string;
    fields: Field[];
    method?: string;
  } | null>(null);
  const [archive, setArchive] = useState<string | null>(null);
  const remove = useMutation({
    mutationFn: () => api(`/academics/classrooms/${archive}/archive`, "POST"),
    onSuccess: () => {
      setArchive(null);
      cache.invalidateQueries({ queryKey: ["catalog"] });
    },
  });
  if (query.isLoading) return <Loading />;
  if (!query.data)
    return <ErrorState error={query.error} retry={() => query.refetch()} />;
  const d = query.data;
  const fields = (name = "", grade = "10", year = ""): Field[] => [
    { name: "name", label: "Classroom name", value: name },
    {
      name: "grade_level",
      label: "Grade level",
      type: "number",
      min: 6,
      max: 12,
      value: grade,
    },
    {
      name: "academic_year_id",
      label: "Academic year",
      type: "select",
      value: year,
      options: d.years
        .filter((y) => y.is_active)
        .map((y) => ({ value: y.id, label: y.name })),
    },
  ];
  return (
    <>
      <PageHeader
        title="Classrooms"
        description="One shared classroom per academic year. Join an existing classroom instead of creating a subject-specific duplicate."
        action={
          <Button
            variant="primary"
            disabled={!d.years.some((y) => y.is_active)}
            onClick={() =>
              setEditor({
                title: "Create classroom",
                path: "/academics/classrooms",
                fields: fields(),
              })
            }
          >
            Create classroom
          </Button>
        }
      />
      <ErrorState error={query.error} />
      {!d.years.length && (
        <p className="notice">
          Start by{" "}
          <Link to="/settings/academics">creating an academic year</Link>. Both
          semesters are created automatically.
        </p>
      )}
      <div className="cards">
        {d.classrooms.map((c) => (
          <Card key={c.id}>
            <h2>
              {c.name} · Grade {c.grade_level}
            </h2>
            <p>{c.academic_year}</p>
            <p>
              {c.student_count} approved students ·{" "}
              {c.is_owner ? "You own this classroom" : `Owner: ${c.owner_name}`}
            </p>
            {!c.is_active && <p>Archived</p>}
            <div className="actions">
              {c.can_view && (
                <Link to={`/classrooms/${c.id}`}>View classroom</Link>
              )}
              {c.is_owner && (
                <>
                  <Button
                    onClick={() =>
                      setEditor({
                        title: "Edit classroom",
                        path: `/academics/classrooms/${c.id}`,
                        method: "PUT",
                        fields: fields(
                          c.name,
                          String(c.grade_level),
                          c.academic_year_id,
                        ),
                      })
                    }
                  >
                    Edit
                  </Button>
                  <Button onClick={() => setArchive(c.id)}>Archive</Button>
                </>
              )}
              {!c.is_owner && <Link to="/subjects">Request to teach</Link>}
            </div>
          </Card>
        ))}
      </div>
      {!d.classrooms.length && (
        <Empty>No classrooms yet. Create the first shared classroom.</Empty>
      )}
      {editor && <ResourceForm {...editor} onClose={() => setEditor(null)} />}
      {archive && (
        <Dialog title="Archive classroom?" onClose={() => setArchive(null)}>
          <p>
            Enrollment and teaching dependencies must be resolved first. History
            is retained.
          </p>
          <ErrorState error={remove.error} />
          <Button
            variant="danger"
            disabled={remove.isPending}
            onClick={() => remove.mutate()}
          >
            Confirm archive
          </Button>
        </Dialog>
      )}
    </>
  );
}
