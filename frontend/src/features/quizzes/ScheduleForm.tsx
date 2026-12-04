import { useEffect, useId, useState } from "react";
import {
  durationMinutes,
  isFutureOpening,
  openingTime,
  scheduleLabel,
} from "./scheduling";
import type { ScheduleMode } from "./scheduling";

type Payload = {
  schedule_mode: ScheduleMode;
  duration_minutes: number;
  opens_at?: string;
};
export function ScheduleForm({
  busy,
  prerequisites,
  onPublish,
}: {
  busy: boolean;
  prerequisites: string[];
  onPublish: (payload: Payload) => void;
}) {
  const [mode, setMode] = useState<ScheduleMode>("immediate");
  const [date, setDate] = useState("");
  const [hour, setHour] = useState("");
  const [minute, setMinute] = useState("");
  const [duration, setDuration] = useState("20");
  const [preset, setPreset] = useState("20");
  const [now, setNow] = useState(() => Date.now());
  const id = useId();
  const timezone = Intl.DateTimeFormat().resolvedOptions().timeZone;
  useEffect(() => {
    const timer = window.setInterval(() => setNow(Date.now()), 1000);
    return () => window.clearInterval(timer);
  }, []);
  const minutes = durationMinutes(duration);
  const opening = openingTime(date, hour, minute);
  const closing =
    opening && minutes !== null
      ? new Date(opening.getTime() + minutes * 60000)
      : null;
  const scheduleErrors = [
    ...(minutes === null
      ? ["Enter a whole-number duration from 1 to 1440 minutes."]
      : []),
    ...(mode === "scheduled" && !opening
      ? [
          "Choose a complete, valid opening date and 24-hour time. Times skipped by a daylight-saving change are unavailable.",
        ]
      : []),
    ...(mode === "scheduled" && opening && opening.getTime() <= now
      ? ["Choose an opening time in the future."]
      : []),
  ];
  if (mode === "scheduled" && closing && closing.getFullYear() > 9999)
    scheduleErrors.push(
      "Choose a closing date within the supported date range.",
    );
  const reasons = [
    ...prerequisites,
    ...scheduleErrors,
    ...(busy ? ["Wait for the current save to finish."] : []),
  ];
  return (
    <form
      className="panel assessment-scheduling"
      aria-label="Assessment scheduling"
      noValidate
      onSubmit={(event) => {
        event.preventDefault();
        // Recheck at submission, including time elapsed since the last render.
        if (
          reasons.length ||
          minutes === null ||
          (mode === "scheduled" && (!opening || !isFutureOpening(opening)))
        )
          return;
        onPublish({
          schedule_mode: mode,
          duration_minutes: minutes,
          ...(mode === "scheduled" && opening
            ? { opens_at: opening.toISOString() }
            : {}),
        });
      }}
    >
      <h2>Review & schedule</h2>
      <p id={`${id}-timezone`} className="muted">
        Scheduling timezone: <strong>{timezone}</strong> (your browser). Times
        use the 24-hour clock. Other school pages display Europe/Belgrade.
      </p>
      <fieldset disabled={busy}>
        <legend>When should the assessment start?</legend>
        <label className="checkbox">
          <input
            type="radio"
            name="schedule_mode"
            value="immediate"
            checked={mode === "immediate"}
            onChange={() => setMode("immediate")}
          />
          Start immediately
        </label>
        <label className="checkbox">
          <input
            type="radio"
            name="schedule_mode"
            value="scheduled"
            checked={mode === "scheduled"}
            onChange={() => setMode("scheduled")}
          />
          Schedule for later
        </label>
      </fieldset>
      {mode === "scheduled" && (
        <div className="form-grid">
          <label>
            Opening date
            <input
              name="opening_date"
              type="date"
              required
              value={date}
              onChange={(e) => setDate(e.target.value)}
              aria-describedby={`${id}-timezone`}
            />
          </label>
          <label>
            Hour (00–23)
            <select
              name="opening_hour"
              required
              value={hour}
              onChange={(e) => setHour(e.target.value)}
            >
              <option value="">Choose hour</option>
              {Array.from({ length: 24 }, (_, i) =>
                String(i).padStart(2, "0"),
              ).map((value) => (
                <option key={value} value={value}>
                  {value}
                </option>
              ))}
            </select>
          </label>
          <label>
            Minute (00–59)
            <select
              name="opening_minute"
              required
              value={minute}
              onChange={(e) => setMinute(e.target.value)}
            >
              <option value="">Choose minute</option>
              {Array.from({ length: 60 }, (_, i) =>
                String(i).padStart(2, "0"),
              ).map((value) => (
                <option key={value} value={value}>
                  {value}
                </option>
              ))}
            </select>
          </label>
        </div>
      )}
      <div className="form-grid">
        <label>
          Duration preset
          <select
            value={preset}
            disabled={busy}
            onChange={(e) => {
              setPreset(e.target.value);
              if (e.target.value !== "custom") setDuration(e.target.value);
            }}
          >
            <option value="5">5 minutes</option>
            <option value="10">10 minutes</option>
            <option value="20">20 minutes</option>
            <option value="30">30 minutes</option>
            <option value="45">45 minutes</option>
            <option value="60">60 minutes</option>
            <option value="custom">Custom duration</option>
          </select>
        </label>
        <label>
          Duration (minutes)
          <input
            name="duration"
            type="number"
            inputMode="numeric"
            min="1"
            max="1440"
            step="1"
            required
            disabled={busy}
            value={duration}
            onChange={(e) => {
              setDuration(e.target.value);
              setPreset("custom");
            }}
            aria-describedby={`${id}-duration`}
          />
        </label>
      </div>
      <p id={`${id}-duration`} className="muted">
        Enter 1–1440 whole minutes. All students share the closing time; joining
        late does not extend it.
      </p>
      <section
        className="notice"
        aria-label="Scheduling summary"
        aria-live="polite"
      >
        <h3>Scheduling summary</h3>
        <p>Timezone: {timezone}</p>
        {mode === "immediate" ? (
          <>
            <p>Opens: immediately when published, using the server clock.</p>
            <p>
              Closes:{" "}
              {minutes !== null
                ? `${minutes} minutes after opening.`
                : "Enter a valid duration."}
            </p>
            {minutes !== null && (
              <p>
                Estimated closing time:{" "}
                {scheduleLabel(new Date(now + minutes * 60000), timezone)}. The
                server confirms the exact opening and closing times when
                publishing succeeds.
              </p>
            )}
          </>
        ) : (
          <>
            <p>
              Opens:{" "}
              {opening
                ? scheduleLabel(opening, timezone)
                : "Choose a valid date and time."}
            </p>
            <p>
              Closes:{" "}
              {closing
                ? scheduleLabel(closing, timezone)
                : "Calculated from opening time and duration."}
            </p>
          </>
        )}
        <p>Published questions and schedules cannot be changed.</p>
      </section>
      {reasons.length > 0 && (
        <div id={`${id}-reasons`} role="status">
          <p>Publishing is disabled:</p>
          <ul>
            {reasons.map((reason) => (
              <li key={reason}>{reason}</li>
            ))}
          </ul>
        </div>
      )}
      <button
        className="primary"
        disabled={reasons.length > 0}
        aria-describedby={reasons.length ? `${id}-reasons` : undefined}
      >
        Publish assessment
      </button>
    </form>
  );
}
