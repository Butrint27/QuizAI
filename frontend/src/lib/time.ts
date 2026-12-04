export function iana(zone: string) {
  return zone === "Europe/Pristina" ? "Europe/Belgrade" : zone;
}
export function formatTime(value: string, zone = "Europe/Pristina") {
  return new Date(value).toLocaleString(undefined, {
    dateStyle: "medium",
    timeStyle: "short",
    hourCycle: "h23",
    timeZone: iana(zone),
  });
}
export function scheduledOpening(
  date: string,
  hour: string,
  minute: string,
  zone = "Europe/Pristina",
): Date | null {
  if (
    !/^\d{4}-\d{2}-\d{2}$/.test(date) ||
    !/^\d{2}$/.test(hour) ||
    !/^\d{2}$/.test(minute) ||
    Number(hour) > 23 ||
    Number(minute) > 59
  )
    return null;
  const wanted = `${date}T${hour}:${minute}:00`;
  const baseline = Date.parse(wanted + "Z");
  if (!Number.isFinite(baseline)) return null;
  const formatter = new Intl.DateTimeFormat("en-CA", {
    timeZone: iana(zone),
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
    hourCycle: "h23",
  });
  let candidate = baseline;
  for (let i = 0; i < 4; i++) {
    const parts = Object.fromEntries(
      formatter
        .formatToParts(new Date(candidate))
        .map((p) => [p.type, p.value]),
    );
    const displayed = `${parts.year}-${parts.month}-${parts.day}T${parts.hour}:${parts.minute}:${parts.second}`;
    if (displayed === wanted) return new Date(candidate);
    candidate += baseline - Date.parse(displayed + "Z");
  }
  return null;
}
