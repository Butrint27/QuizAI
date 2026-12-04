import { useState } from "react";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { api } from "../../api/client";
import { useAuth } from "../auth/context";
import type { Membership } from "./types";
import {
  Card,
  ErrorState,
  Loading,
  Select,
  Button,
  Dialog,
} from "../../components/ui";
export function StudentMemberships() {
  const { user } = useAuth();
  const cache = useQueryClient();
  const [selected, setSelected] = useState("");
  const [confirm, setConfirm] = useState(false);
  const query = useQuery({
    queryKey: ["memberships", user?.id],
    queryFn: () => api<Membership[]>("/student/memberships"),
    refetchInterval: 5000,
    refetchIntervalInBackground: false,
  });
  const rooms = useQuery({
    queryKey: ["public-classrooms"],
    queryFn: () =>
      api<
        {
          id: string;
          name: string;
          grade_level: number;
          academic_year: string;
        }[]
      >("/auth/classrooms"),
  });
  const request = useMutation({
    mutationFn: () =>
      api("/student/enrollments", "POST", { classroom_id: selected }),
    onSuccess: () => {
      setConfirm(false);
      cache.invalidateQueries({ queryKey: ["memberships"] });
      cache.invalidateQueries({ queryKey: ["student-workspace"] });
    },
  });
  const cancel = useMutation({
    mutationFn: (id: string) =>
      api(`/student/enrollments/${id}/cancel`, "POST"),
    onSuccess: () => {
      cache.invalidateQueries({ queryKey: ["memberships"] });
      cache.invalidateQueries({ queryKey: ["student-workspace"] });
    },
  });
  if (query.isLoading) return <Loading />;
  return (
    <Card>
      <h2>My classroom & requests</h2>
      <ErrorState error={query.error || rooms.error || cancel.error} />
      {query.data
        ?.filter((e) => e.status === "approved" || e.status === "pending")
        .map((e) => (
          <div key={e.id}>
            <h3>
              {e.classroom_name} · Grade {e.grade_level}
            </h3>
            <p>
              {e.academic_year} · {e.kind} · {e.status}
            </p>
            {e.status === "pending" && (
              <Button
                disabled={cancel.isPending}
                onClick={() => cancel.mutate(e.id)}
              >
                Cancel pending request
              </Button>
            )}
          </div>
        ))}
      <p className="muted">
        A transfer request leaves your current approved classroom active until
        the destination owner approves it. Historical grades remain available.
      </p>
      <div className="actions">
        <Select
          label="Destination classroom"
          value={selected}
          onChange={(e) => setSelected(e.target.value)}
        >
          <option value="">Choose a classroom</option>
          {rooms.data?.map((c) => (
            <option key={c.id} value={c.id}>
              {c.name} · Grade {c.grade_level} · {c.academic_year}
            </option>
          ))}
        </Select>
        <Button
          disabled={!selected || request.isPending || query.isError}
          onClick={() => setConfirm(true)}
        >
          Request enrollment / transfer
        </Button>
      </div>
      {query.data && (
        <details>
          <summary>Previous requests and memberships</summary>
          {query.data
            .filter((e) => !["approved", "pending"].includes(e.status))
            .map((e) => (
              <p key={e.id}>
                {e.classroom_name} · {e.academic_year} · {e.status}
              </p>
            ))}
        </details>
      )}
      {confirm && (
        <Dialog
          title="Send classroom request?"
          onClose={() => setConfirm(false)}
        >
          <p>The destination classroom owner must approve this request.</p>
          <ErrorState error={request.error} />
          <Button
            variant="primary"
            disabled={request.isPending}
            onClick={() => request.mutate()}
          >
            Confirm request
          </Button>
        </Dialog>
      )}
    </Card>
  );
}
