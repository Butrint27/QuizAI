import { Link, useSearchParams } from "react-router-dom";
import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ErrorMessage, Empty, Loading } from "../../components/ui/Feedback";
import { request } from "../../lib/client";
import { useAcademics } from "./hooks";
import type { Enrollment } from "./types";
export function StudentsPage() {
  const [offset, setOffset] = useState(0);
  const [params, setParams] = useSearchParams();
  const classId = params.get("class") ?? "";
  const [search, setSearch] = useState("");
  const [query, setQuery] = useState("");
  const { classes, subjects, context } = useAcademics(),
    cache = useQueryClient();
  const enrollments = useQuery({
    queryKey: ["students", offset, classId, query],
    queryFn: () =>
      request<{ items: Enrollment[]; has_more: boolean }>(
        `/academics/students?offset=${offset}&q=${encodeURIComponent(query)}${classId ? `&class_id=${classId}` : ""}`,
      ),
  });
  const decision = useMutation({
    mutationFn: ({ id, approve }: { id: string; approve: boolean }) =>
      request(`/academics/enrollments/${id}/decision`, "POST", { approve }),
    onSuccess: () => cache.invalidateQueries({ queryKey: ["students"] }),
  });
  const transfer = useMutation({
    mutationFn: ({ id, target }: { id: string; target: string }) =>
      request(`/academics/enrollments/${id}/transfer`, "POST", {
        target_class_id: target,
      }),
    onSuccess: () => cache.invalidateQueries({ queryKey: ["students"] }),
  });
  return (
    <>
      <div className="page-title">
        <div>
          <h2>Students</h2>
          <p className="muted">
            Review enrollment requests and manage students in your authorized
            teaching classes.
          </p>
        </div>
      </div>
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
          No assigned classes yet.{" "}
          <Link to="/academics/assignments">Create a teaching assignment</Link>{" "}
          to manage enrollments.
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
      <form
        className="panel inline-form filters"
        onSubmit={(event) => {
          event.preventDefault();
          setOffset(0);
          setQuery(search);
        }}
      >
        <label>
          Class
          <select
            value={classId}
            onChange={(event) => {
              setParams(
                event.target.value ? { class: event.target.value } : {},
              );
              setOffset(0);
            }}
          >
            <option value="">All assigned classes</option>
            {classes.data?.map((c) => (
              <option value={c.id} key={c.id}>
                {c.name}
              </option>
            ))}
          </select>
        </label>
        <label>
          Student name
          <input
            value={search}
            onChange={(event) => setSearch(event.target.value)}
            maxLength={100}
            type="search"
          />
        </label>
        <button>Search students</button>
      </form>
      {enrollments.isLoading ? (
        <Loading />
      ) : enrollments.data?.items.length === 0 ? (
        <Empty>No student requests yet.</Empty>
      ) : (
        <div
          className="table-wrap"
          role="region"
          aria-label="Student enrollments"
          tabIndex={0}
        >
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
              {enrollments.data?.items.map((e) => (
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
                    <Link to={`/results?student_id=${e.student?.id}`}>
                      View academic performance
                    </Link>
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
                          className="danger"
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
      {(offset > 0 || enrollments.data?.has_more) && (
        <div className="actions">
          <button
            disabled={offset === 0}
            onClick={() => setOffset(Math.max(0, offset - 100))}
          >
            Previous students
          </button>
          <button
            disabled={!enrollments.data?.has_more}
            onClick={() => setOffset(offset + 100)}
          >
            Next students
          </button>
        </div>
      )}
    </>
  );
}
