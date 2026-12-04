import { useState } from "react";
import { useServerClock } from "../../hooks/useServerClock";
import { formatTime, scheduledOpening } from "../../lib/time";
import { Input, Select, Button } from "../../components/ui";
export type SchedulePayload = {
  schedule_mode: "immediate" | "scheduled";
  duration_minutes: number;
  opens_at?: string;
};
export function ScheduleForm({
  duration,
  timezone,
  serverNow,
  busy,
  reasons = [],
  summary,
  onConfirm,
  label = "Confirm publication",
}: {
  duration: number;
  timezone: string;
  serverNow: string;
  busy: boolean;
  reasons?: string[];
  summary: {
    title: string;
    classroom: string;
    subject: string;
    questions: number;
    points: string;
    eligible: number;
  };
  onConfirm: (v: SchedulePayload) => void;
  label?: string;
}) {
  const [mode, setMode] = useState<"immediate" | "scheduled">("immediate");
  const [date, setDate] = useState("");
  const [hour, setHour] = useState("");
  const [minute, setMinute] = useState("");
  const [minutes, setMinutes] = useState(String(duration));
  const current = useServerClock(serverNow);
  const opening =
    mode === "immediate"
      ? new Date(current)
      : scheduledOpening(date, hour, minute, timezone);
  const n = Number(minutes);
  const valid = /^\d+$/.test(minutes) && n >= 1 && n <= 1440;
  const closing =
    opening && valid ? new Date(opening.getTime() + n * 60000) : null;
  const missing = [
    ...reasons,
    ...(!valid ? ["Enter 1–1440 whole minutes."] : []),
    ...(mode === "scheduled" && (!opening || opening.getTime() <= current)
      ? [
          "Choose a complete, valid future date and 24-hour time in the school timezone.",
        ]
      : []),
    ...(busy ? ["Wait for the current request to finish."] : []),
  ];
  return (
    <form
      className="stack"
      onSubmit={(e) => {
        e.preventDefault();
        if (!missing.length && opening && valid)
          onConfirm({
            schedule_mode: mode,
            duration_minutes: n,
            ...(mode === "scheduled"
              ? { opens_at: opening.toISOString() }
              : {}),
          });
      }}
    >
      <fieldset disabled={busy}>
        <legend>Opening schedule</legend>
        <label className="checkbox">
          <input
            type="radio"
            name="mode"
            checked={mode === "immediate"}
            onChange={() => setMode("immediate")}
          />
          Start immediately
        </label>
        <label className="checkbox">
          <input
            type="radio"
            name="mode"
            checked={mode === "scheduled"}
            onChange={() => setMode("scheduled")}
          />
          Schedule for later
        </label>
      </fieldset>
      <p className="muted">
        School timezone: <strong>{timezone}</strong>. Times use a 24-hour clock.
      </p>
      {mode === "scheduled" && (
        <div className="fields">
          <Input
            label="Opening date"
            type="date"
            required
            value={date}
            onChange={(e) => setDate(e.target.value)}
          />
          <div className="fields">
            <Select
              label="Hour (00–23)"
              required
              value={hour}
              onChange={(e) => setHour(e.target.value)}
            >
              <option value="">Hour</option>
              {Array.from({ length: 24 }, (_, i) =>
                String(i).padStart(2, "0"),
              ).map((v) => (
                <option value={v} key={v}>
                  {v}
                </option>
              ))}
            </Select>
            <Select
              label="Minute (00–59)"
              required
              value={minute}
              onChange={(e) => setMinute(e.target.value)}
            >
              <option value="">Minute</option>
              {Array.from({ length: 60 }, (_, i) =>
                String(i).padStart(2, "0"),
              ).map((v) => (
                <option value={v} key={v}>
                  {v}
                </option>
              ))}
            </Select>
          </div>
        </div>
      )}
      <div className="fields">
        <Select
          label="Duration preset"
          value={
            ["5", "10", "20", "30", "45", "60"].includes(minutes)
              ? minutes
              : "custom"
          }
          onChange={(e) => {
            if (e.target.value !== "custom") setMinutes(e.target.value);
          }}
        >
          <option value="custom">Custom duration</option>
          {[5, 10, 20, 30, 45, 60].map((n) => (
            <option key={n} value={n}>
              {n} minutes
            </option>
          ))}
        </Select>
        <Input
          label="Duration (minutes)"
          type="number"
          min={1}
          max={1440}
          step={1}
          value={minutes}
          onChange={(e) => setMinutes(e.target.value)}
        />
      </div>
      <section className="notice" aria-label="Publication summary">
        <h3>{summary.title}</h3>
        <p>
          {summary.classroom} · {summary.subject}
        </p>
        <p>
          {summary.eligible} eligible students · {summary.questions} questions ·{" "}
          {summary.points} points
        </p>
        <p>
          Opens:{" "}
          {mode === "immediate"
            ? "Immediately on the backend clock"
            : opening
              ? formatTime(opening.toISOString(), timezone)
              : "Choose a valid date and time"}
        </p>
        <p>
          Closes:{" "}
          {closing
            ? formatTime(closing.toISOString(), timezone)
            : "Calculated from duration"}
          {mode === "immediate" ? " (estimate until confirmed)" : ""}
        </p>
        <p>Results: immediately after each individual submission.</p>
        <small>
          Late entry receives only the remaining shared time. Immediate feedback
          can reveal answers while classmates are still participating.
        </small>
      </section>
      {missing.length > 0 && (
        <div role="status">
          <strong>Publication is disabled:</strong>
          <ul>
            {missing.map((reason) => (
              <li key={reason}>{reason}</li>
            ))}
          </ul>
        </div>
      )}
      <Button variant="primary" disabled={missing.length > 0}>
        {label}
      </Button>
    </form>
  );
}
