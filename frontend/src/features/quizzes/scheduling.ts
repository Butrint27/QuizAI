export type ScheduleMode = "immediate" | "scheduled";

export function openingTime(
  date: string,
  hour: string,
  minute: string,
): Date | null {
  if (
    !/^\d{4}-\d{2}-\d{2}$/.test(date) ||
    !/^\d{2}$/.test(hour) ||
    !/^\d{2}$/.test(minute)
  )
    return null;
  const [year, month, day] = date.split("-").map(Number);
  const h = Number(hour),
    m = Number(minute);
  if (
    year < 1000 ||
    month < 1 ||
    month > 12 ||
    day < 1 ||
    day > 31 ||
    h > 23 ||
    m > 59
  )
    return null;
  const value = new Date(`${date}T${hour}:${minute}:00`);
  // Reject normalized dates and nonexistent local times during a DST transition.
  if (
    !Number.isFinite(value.getTime()) ||
    value.getFullYear() !== year ||
    value.getMonth() + 1 !== month ||
    value.getDate() !== day ||
    value.getHours() !== h ||
    value.getMinutes() !== m
  )
    return null;
  return value;
}

export function durationMinutes(raw: string): number | null {
  if (!/^\d+$/.test(raw)) return null;
  const value = Number(raw);
  return Number.isInteger(value) && value >= 1 && value <= 1440 ? value : null;
}

export function scheduleLabel(value: Date, timezone: string): string {
  return new Intl.DateTimeFormat("en-GB", {
    timeZone: timezone,
    day: "2-digit",
    month: "short",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
    hourCycle: "h23",
    timeZoneName: "shortOffset",
  }).format(value);
}

export function isFutureOpening(opening: Date): boolean {
  return opening.getTime() > Date.now();
}
