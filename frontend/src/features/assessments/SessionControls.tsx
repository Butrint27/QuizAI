import { useRef, useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { api } from "../../api/client";
import { Button, Dialog, Input, ErrorState } from "../../components/ui";
import { ScheduleForm } from "./ScheduleForm";
import type { Monitor } from "./monitorTypes";
export function SessionControls({ session: s }: { session: Monitor }) {
  const cache = useQueryClient();
  const [extend, setExtend] = useState(false);
  const [reschedule, setReschedule] = useState(false);
  const [minutes, setMinutes] = useState("10");
  const key = useRef(crypto.randomUUID());
  const action = useMutation({
    mutationFn: ({
      name,
      body,
      method = "POST",
    }: {
      name: string;
      body?: unknown;
      method?: string;
    }) => api(`/sessions/${s.id}/${name}`, method, body),
    onSuccess: () => {
      cache.invalidateQueries();
      setExtend(false);
      setReschedule(false);
    },
  });
  const active = s.status === "active",
    upcoming = s.status === "upcoming";
  if (!active && !upcoming) return null;
  return (
    <>
      <div className="actions" style={{ marginTop: 20 }}>
        <Button disabled={action.isPending} onClick={() => setExtend(true)}>
          Extend deadline
        </Button>
        {upcoming && (
          <Button
            disabled={action.isPending}
            onClick={() => setReschedule(true)}
          >
            Reschedule
          </Button>
        )}
        {active && (
          <Button
            variant="danger"
            disabled={action.isPending}
            onClick={() => {
              if (
                window.confirm(
                  "Close now and finalize all saved work? Submitted grades remain unchanged. Never-started students remain missing.",
                )
              )
                action.mutate({ name: "close" });
            }}
          >
            Close assessment now
          </Button>
        )}
        {!s.participating && !s.submitted_count && (
          <Button
            disabled={action.isPending}
            onClick={() => {
              if (
                window.confirm(
                  "Cancel this session? Its approved question set remains preserved.",
                )
              )
                action.mutate({ name: "cancel" });
            }}
          >
            Cancel session
          </Button>
        )}
      </div>
      <ErrorState error={action.error} />
      {extend && (
        <Dialog
          title="Extend shared deadline"
          onClose={() => {
            if (!action.isPending) setExtend(false);
          }}
        >
          <p>
            Every unfinished attempt receives the same new closing time.
            Submitted grades remain unchanged. The total window cannot exceed 24
            hours.
          </p>
          <Input
            label="Additional minutes"
            type="number"
            min="1"
            max="1440"
            step="1"
            value={minutes}
            onChange={(e) => setMinutes(e.target.value)}
          />
          <ErrorState error={action.error} />
          <Button
            variant="primary"
            disabled={
              action.isPending ||
              !Number.isInteger(Number(minutes)) ||
              Number(minutes) < 1 ||
              Number(minutes) > 1440
            }
            onClick={() =>
              action.mutate({
                name: "extend",
                body: { additional_minutes: Number(minutes) },
              })
            }
          >
            Confirm deadline extension
          </Button>
        </Dialog>
      )}
      {reschedule && (
        <Dialog
          title="Reschedule unopened assessment"
          onClose={() => {
            if (!action.isPending) setReschedule(false);
          }}
        >
          <ErrorState error={action.error} />
          <ScheduleForm
            timezone={s.timezone}
            serverNow={s.server_now}
            duration={s.configured_duration_minutes}
            busy={action.isPending}
            reasons={[]}
            label="Confirm new schedule"
            summary={{
              title: s.title,
              classroom: s.classroom_name,
              subject: s.subject_name,
              questions: s.question_count,
              points: s.max_points,
              eligible: s.current_eligible_count,
            }}
            onConfirm={(body) =>
              action.mutate({
                name: "schedule",
                method: "PUT",
                body: { ...body, request_id: key.current },
              })
            }
          />
        </Dialog>
      )}
    </>
  );
}
