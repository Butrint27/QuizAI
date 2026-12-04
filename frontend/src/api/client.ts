const BASE = import.meta.env.VITE_API_BASE_URL || "/api/v1";
let epoch = 0;
export const authEpoch = () => epoch;
export const changeAuthEpoch = () => ++epoch;
export type FieldError = { field: string; message: string };
export class ApiError extends Error {
  status: number;
  fields: FieldError[];
  constructor(message: string, status: number, fields: FieldError[] = []) {
    super(message);
    this.status = status;
    this.fields = fields;
  }
}
export function csrf() {
  return (
    document.cookie
      .split("; ")
      .find((c) => c.startsWith("quizai_csrf="))
      ?.slice("quizai_csrf=".length) ?? ""
  );
}
export async function api<T>(
  path: string,
  method = "GET",
  body?: unknown,
): Promise<T> {
  const version = epoch;
  const hadSession = Boolean(csrf());
  let response: Response;
  try {
    response = await fetch(`${BASE}${path}`, {
      method,
      credentials: "include",
      headers: {
        ...(body === undefined ? {} : { "Content-Type": "application/json" }),
        ...(method === "GET" ? {} : { "X-CSRF-Token": csrf() }),
      },
      ...(body === undefined ? {} : { body: JSON.stringify(body) }),
    });
  } catch {
    throw new ApiError(
      "Cannot reach QuizAI. Check your connection and that the backend is running.",
      0,
    );
  }
  if (!response.ok) {
    const data = await response.json().catch(() => ({}));
    if (
      response.status === 401 &&
      path !== "/auth/login" &&
      hadSession &&
      version === epoch
    )
      window.dispatchEvent(new Event("quizai-session-expired"));
    throw new ApiError(
      typeof data.detail === "string"
        ? data.detail
        : "The request could not be completed.",
      response.status,
      Array.isArray(data.errors) ? data.errors : [],
    );
  }
  if (response.status === 204) return undefined as T;
  try {
    return await response.json();
  } catch {
    throw new ApiError(
      "The server returned an invalid response. Retry shortly.",
      response.status,
    );
  }
}
export async function exportCsv(path: string) {
  const response = await fetch(`${BASE}${path}`, { credentials: "include" });
  if (!response.ok)
    throw new ApiError(
      "Export failed. Check your filters and access.",
      response.status,
    );
  const url = URL.createObjectURL(await response.blob());
  const link = document.createElement("a");
  link.href = url;
  link.download = "quizai-gradebook.csv";
  link.click();
  URL.revokeObjectURL(url);
}
