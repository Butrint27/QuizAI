import { useState } from "react";
import { Link } from "react-router-dom";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { api } from "../../api/client";
import { useAuth } from "../auth/context";
import { useCatalog } from "./hooks";
import {
  PageHeader,
  Card,
  Button,
  Loading,
  Empty,
  ErrorState,
  Dialog,
} from "../../components/ui";
import { ResourceForm } from "../../components/ui/ResourceForm";
export function SubjectsPage() {
  const { user } = useAuth();
  const query = useCatalog();
  const cache = useQueryClient();
  const [request, setRequest] = useState(false);
  const [archive, setArchive] = useState<string | null>(null);
  const remove = useMutation({
    mutationFn: () => api(`/academics/assignments/${archive}/archive`, "POST"),
    onSuccess: () => {
      setArchive(null);
      cache.invalidateQueries({ queryKey: ["catalog"] });
    },
  });
  if (query.isLoading) return <Loading />;
  if (!query.data)
    return <ErrorState error={query.error} retry={() => query.refetch()} />;
  const d = query.data;
  const own = d.assignments.filter((a) => a.teacher_id === user?.id);
  return (
    <>
      <PageHeader
        title="Subjects & teaching"
        description="Request a subject in a shared classroom. Its owner approves the assignment."
        action={
          <Button variant="primary" onClick={() => setRequest(true)}>
            Request teaching assignment
          </Button>
        }
      />
      <ErrorState error={query.error} />
      <p>
        <Link to="/settings/academics">
          Manage shared subjects and academic years
        </Link>
      </p>
      <div className="cards">
        {own.map((a) => (
          <Card key={a.id}>
            <h2>{a.subject_name}</h2>
            <p>
              {a.classroom_name} · {a.academic_year} · Semester{" "}
              {a.semester_number}
            </p>
            <p>
              Status: {a.status}
              {!a.is_active ? " (archived)" : ""}
            </p>
            <div className="actions">
              {a.status === "approved" && a.is_active && (
                <Link to={`/subjects/${a.id}/curriculum`}>
                  Manage chapters & topics
                </Link>
              )}
              <Button onClick={() => setArchive(a.id)}>
                Archive assignment
              </Button>
            </div>
          </Card>
        ))}
      </div>
      {!own.length && (
        <Empty>
          No teaching assignments yet. Select an existing classroom and shared
          subject to get started.
        </Empty>
      )}
      {request && (
        <ResourceForm
          title="Request teaching assignment"
          path="/academics/assignments"
          onClose={() => setRequest(false)}
          fields={[
            {
              name: "classroom_id",
              label: "Classroom",
              type: "select",
              options: d.classrooms
                .filter((c) => c.is_active)
                .map((c) => ({
                  value: c.id,
                  label: `${c.name} · ${c.academic_year}`,
                })),
            },
            {
              name: "subject_id",
              label: "Subject",
              type: "select",
              options: d.subjects
                .filter((s) => s.is_active)
                .map((s) => ({ value: s.id, label: s.name })),
            },
            {
              name: "semester_id",
              label: "Semester",
              type: "select",
              options: d.semesters
                .filter((s) => s.is_active)
                .map((s) => ({
                  value: s.id,
                  label: `${d.years.find((y) => y.id === s.academic_year_id)?.name} · Semester ${s.number}`,
                })),
            },
          ]}
        />
      )}
      {archive && (
        <Dialog
          title="Archive teaching assignment?"
          onClose={() => setArchive(null)}
        >
          <p>
            Historical assessments and grades stay available. Active assessments
            must be closed first.
          </p>
          <ErrorState error={remove.error} />
          <Button disabled={remove.isPending} onClick={() => remove.mutate()}>
            Confirm archive
          </Button>
        </Dialog>
      )}
    </>
  );
}
