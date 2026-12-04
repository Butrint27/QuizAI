import { useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "../../api/client";
import { useAuth } from "../auth/context";
import { useCatalog } from "./hooks";
import type { Membership } from "./types";
import {
  PageHeader,
  Input,
  Select,
  Button,
  Loading,
  Empty,
  ErrorState,
  Pagination,
} from "../../components/ui";
export function StudentsPage() {
  const { user } = useAuth();
  const [params, setParams] = useSearchParams();
  const classId = params.get("classroom") ?? "";
  const [search, setSearch] = useState("");
  const [q, setQ] = useState("");
  const [offset, setOffset] = useState(0);
  const cache = useQueryClient();
  const catalog = useCatalog();
  const query = useQuery({
    queryKey: ["students", user?.id, classId, q, offset],
    queryFn: () =>
      api<Membership[]>(
        `/academics/students?offset=${offset}&q=${encodeURIComponent(q)}${classId ? `&classroom_id=${classId}` : ""}`,
      ),
    refetchInterval: 5000,
    refetchIntervalInBackground: false,
  });
  const decide = useMutation({
    mutationFn: ({ id, approve }: { id: string; approve: boolean }) =>
      api(`/academics/enrollments/${id}/decision`, "POST", { approve }),
    onSuccess: () => {
      cache.invalidateQueries({ queryKey: ["students"] });
      cache.invalidateQueries({ queryKey: ["catalog"] });
    },
  });
  const withdraw = useMutation({
    mutationFn: (id: string) =>
      api(`/academics/enrollments/${id}/withdraw`, "POST"),
    onSuccess: () => {
      cache.invalidateQueries();
    },
  });
  return (
    <>
      <PageHeader
        title="Students"
        description="Owners review enrollment and incoming transfer requests. Assigned teachers see only approved students."
      />
      <ErrorState
        error={query.error || catalog.error || decide.error || withdraw.error}
      />
      <form
        className="actions panel"
        onSubmit={(e) => {
          e.preventDefault();
          setOffset(0);
          setQ(search);
        }}
      >
        <Input
          label="Search students"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
        />
        <Select
          label="Classroom filter"
          value={classId}
          onChange={(e) => {
            setParams(e.target.value ? { classroom: e.target.value } : {});
            setOffset(0);
          }}
        >
          <option value="">All authorized classrooms</option>
          {catalog.data?.classrooms
            .filter((c) => c.can_view)
            .map((c) => (
              <option key={c.id} value={c.id}>
                {c.name} · {c.academic_year}
              </option>
            ))}
        </Select>
        <Button>Search</Button>
      </form>
      {query.isLoading ? (
        <Loading />
      ) : !query.data ? (
        <Button onClick={() => query.refetch()}>Retry students</Button>
      ) : !query.data.length ? (
        <Empty>No students or requests in these classrooms.</Empty>
      ) : (
        <div
          className="table-wrap"
          role="region"
          aria-label="Students"
          tabIndex={0}
        >
          <table>
            <thead>
              <tr>
                <th>Student</th>
                <th>Classroom</th>
                <th>Status</th>
                <th>Request</th>
                <th>Actions</th>
              </tr>
            </thead>
            <tbody>
              {query.data.map((e) => (
                <tr key={e.id}>
                  <td>
                    {e.student?.first_name} {e.student?.last_name}
                    <small>{e.student?.email}</small>
                  </td>
                  <td>
                    {e.classroom_name}
                    <small>{e.academic_year}</small>
                  </td>
                  <td>{e.status}</td>
                  <td>{e.kind}</td>
                  <td>
                    {e.can_review ? (
                      <div className="actions">
                        <Button
                          variant="primary"
                          disabled={decide.isPending}
                          onClick={() =>
                            decide.mutate({ id: e.id, approve: true })
                          }
                        >
                          Approve
                        </Button>
                        <Button
                          disabled={decide.isPending}
                          onClick={() =>
                            decide.mutate({ id: e.id, approve: false })
                          }
                        >
                          Reject
                        </Button>
                      </div>
                    ) : e.status === "approved" ? (
                      <>
                        <Link to={`/gradebook?student_id=${e.student_id}`}>
                          Authorized grades
                        </Link>
                        {e.can_manage && (
                          <Button
                            disabled={withdraw.isPending}
                            onClick={() => {
                              if (
                                window.confirm(
                                  "Withdraw this approved classroom membership? Historical grades remain preserved.",
                                )
                              )
                                withdraw.mutate(e.id);
                            }}
                          >
                            Withdraw membership
                          </Button>
                        )}
                      </>
                    ) : (
                      "—"
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      <Pagination
        offset={offset}
        count={query.data?.length ?? 0}
        setOffset={setOffset}
      />
    </>
  );
}
