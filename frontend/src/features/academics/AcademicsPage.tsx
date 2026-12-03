import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  ErrorMessage,
  Empty,
  Loading,
  PageTitle,
} from "../../components/ui/Feedback";
import { request } from "../../lib/client";
import { useAcademics } from "./hooks";
import type { Enrollment } from "./types";
export function AcademicsPage() {
  const [offset, setOffset] = useState(0);
  const { classes, subjects, context } = useAcademics(),
    cache = useQueryClient();
  const enrollments = useQuery({
    queryKey: ["enrollments", offset],
    queryFn: () =>
      request<Enrollment[]>(`/academics/enrollments?offset=${offset}`),
  });
  const decision = useMutation({
    mutationFn: ({ id, approve }: { id: string; approve: boolean }) =>
      request(`/academics/enrollments/${id}/decision`, "POST", { approve }),
    onSuccess: () => cache.invalidateQueries({ queryKey: ["enrollments"] }),
  });
  const transfer = useMutation({
    mutationFn: ({ id, target }: { id: string; target: string }) =>
      request(`/academics/enrollments/${id}/transfer`, "POST", {
        target_class_id: target,
      }),
    onSuccess: () => cache.invalidateQueries({ queryKey: ["enrollments"] }),
  });
  return (
    <>
      <PageTitle
        title="Classes & students"
        description="Your teaching assignments and student enrollment requests."
      />
      <ErrorMessage
        error={
          classes.error ||
          subjects.error ||
          context.error ||
          enrollments.error ||
          decision.error ||
          transfer.error
        }
      />
      {classes.isLoading ? (
        <Loading />
      ) : classes.data?.length === 0 ? (
        <Empty>
          No teaching assignments yet. Create your teacher account and import
          your academic configuration using the documented setup commands.
        </Empty>
      ) : (
        <div className="cards">
          {classes.data?.map((c) => (
            <article className="card" key={c.id}>
              <h2>{c.name}</h2>
              <p>Grade {c.grade_level}</p>
              <p>
                {context.data?.assignments
                  .filter((a) => a.class_id === c.id)
                  .map(
                    (a) =>
                      subjects.data?.find((s) => s.id === a.subject_id)?.name,
                  )
                  .join(" · ")}
              </p>
            </article>
          ))}
        </div>
      )}
      <h2 className="subheading">Student enrollments</h2>
      {enrollments.data?.length === 0 ? (
        <Empty>No student requests yet.</Empty>
      ) : (
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Student</th>
                <th>Class</th>
                <th>Status</th>
                <th>Review</th>
              </tr>
            </thead>
            <tbody>
              {enrollments.data?.map((e) => (
                <tr key={e.id}>
                  <td>
                    {e.student?.first_name} {e.student?.last_name}
                    <small>{e.student?.email}</small>
                  </td>
                  <td>
                    {classes.data?.find((c) => c.id === e.class_id)?.name}
                  </td>
                  <td>
                    <span className="status-badge">{e.status}</span>
                  </td>
                  <td>
                    {e.status === "pending" && (
                      <div className="actions">
                        <button
                          disabled={decision.isPending}
                          onClick={() =>
                            decision.mutate({ id: e.id, approve: true })
                          }
                        >
                          Approve
                        </button>
                        <button
                          disabled={decision.isPending}
                          onClick={() =>
                            decision.mutate({ id: e.id, approve: false })
                          }
                        >
                          Reject
                        </button>
                      </div>
                    )}
                    {e.status === "approved" && (
                      <form
                        className="inline-form"
                        onSubmit={(event) => {
                          event.preventDefault();
                          const target = String(
                            new FormData(event.currentTarget).get("target"),
                          );
                          if (
                            window.confirm(
                              "Transfer this student while preserving their academic history?",
                            )
                          )
                            transfer.mutate({ id: e.id, target });
                        }}
                      >
                        <label>
                          Transfer to
                          <select name="target" required defaultValue="">
                            <option value="" disabled>
                              Select another class
                            </option>
                            {classes.data
                              ?.filter((c) => c.id !== e.class_id)
                              .map((c) => (
                                <option value={c.id} key={c.id}>
                                  {c.name}
                                </option>
                              ))}
                          </select>
                        </label>
                        <button disabled={transfer.isPending}>
                          Transfer student
                        </button>
                      </form>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      <div className="actions">
        <button
          disabled={offset === 0}
          onClick={() => setOffset(Math.max(0, offset - 100))}
        >
          Previous students
        </button>
        <button
          disabled={!enrollments.data || enrollments.data.length < 100}
          onClick={() => setOffset(offset + 100)}
        >
          Next students
        </button>
      </div>
    </>
  );
}
