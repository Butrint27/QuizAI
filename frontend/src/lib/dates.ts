export function formatDate(value: string | null | undefined) {
  return value
    ? new Date(value).toLocaleString(undefined, {
        dateStyle: "medium",
        timeStyle: "short",
        timeZone: "Europe/Belgrade",
      })
    : "Not scheduled";
}
