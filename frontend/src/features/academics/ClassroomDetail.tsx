import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "../../api/client";
import { useAuth } from "../auth/context";
import type { Classroom, Assignment, Membership } from "./types";
import {
  PageHeader,
  Card,
  Loading,
  ErrorState,
  Button,
} from "../../components/ui";
import { ResourceForm } from "../../components/ui/ResourceForm";
export function ClassroomDetail() {
  const { id } = useParams();
  const { user } = useAuth();
  const cache = useQueryClient();
  const [transfer, setTransfer] = useState(false);
  const query = useQuery({
    queryKey: ["classroom", user?.id, id],
    queryFn: () =>
      api<{
        classroom: Classroom;
        assignments: Assignment[];
        students: Membership[];
      }>(`/academics/classrooms/${id}`),
    refetchInterval: 5000,
    refetchIntervalInBackground: false,
  });
  const decision = useMutation({
    mutationFn: ({
      assignment,
      approve,
    }: {
      assignment: string;
      approve: boolean;
    }) =>
      api(`/academics/assignments/${assignment}/decision`, "POST", { approve }),
    onSuccess: () => {
      cache.invalidateQueries({ queryKey: ["classroom"] });
      cache.invalidateQueries({ queryKey: ["catalog"] });
    },
  });
  if (query.isLoading) return <Loading />;
  if (!query.data)
    return <ErrorState error={query.error} retry={() => query.refetch()} />;
  const d = query.data;
  return (
    <>
      <PageHeader
        title={`${d.classroom.name} · Grade ${d.classroom.grade_level}`}
        description={d.classroom.academic_year}
        action={
          d.classroom.is_owner ? (
            <Button onClick={() => setTransfer(true)}>
              Transfer ownership
            </Button>
          ) : undefined
        }
      />
      <ErrorState error={query.error || decision.error} />
      <div className="stack">
        <Card>
          <h2>Students & enrollment</h2>
          <p>
            {d.students.filter((s) => s.status === "approved").length} approved
            students
          </p>
          <Link to={`/students?classroom=${id}`}>
            Review students and requests
          </Link>
        </Card>
        <Card>
          <h2>Teachers & subjects</h2>
          {d.assignments.map((a) => (
            <div key={a.id} className="actions between">
              <p>
                {a.teacher_name} · {a.subject_name} · Semester{" "}
                {a.semester_number} · {a.status}
              </p>
              {d.classroom.is_owner && a.status === "pending" && (
                <div className="actions">
                  <Button
                    variant="primary"
                    disabled={decision.isPending}
                    onClick={() =>
                      decision.mutate({ assignment: a.id, approve: true })
                    }
                  >
                    Approve teaching request
                  </Button>
                  <Button
                    disabled={decision.isPending}
                    onClick={() =>
                      decision.mutate({ assignment: a.id, approve: false })
                    }
                  >
                    Reject teaching request
                  </Button>
                </div>
              )}
            </div>
          ))}
        </Card>
        <Card>
          <h2>Assessments</h2>
          <p>
            Each teacher manages their authorized subject assessments and
            private gradebook.
          </p>
          <Link to="/quizzes">View my assessments</Link>
        </Card>
      </div>
      {transfer && (
        <ResourceForm
          title="Transfer classroom ownership"
          path={`/academics/classrooms/${id}/ownership`}
          onClose={() => setTransfer(false)}
          onSuccess={() => cache.invalidateQueries({ queryKey: ["classroom"] })}
          fields={[
            {
              name: "teacher_id",
              label: "New classroom owner",
              type: "select",
              options: d.assignments
                .filter(
                  (a) =>
                    a.status === "approved" &&
                    a.is_active &&
                    a.teacher_id !== user?.id,
                )
                .filter(
                  (a, i, all) =>
                    all.findIndex((x) => x.teacher_id === a.teacher_id) === i,
                )
                .map((a) => ({ value: a.teacher_id, label: a.teacher_name })),
            },
          ]}
        />
      )}
    </>
  );
}
