export class ApiError extends Error {
  status: number;
  constructor(message: string, status: number) {
    super(message);
    this.status = status;
  }
}
export function csrfToken() {
  return (
    document.cookie
      .split("; ")
      .find((v) => v.startsWith("quizai_csrf="))
      ?.split("=")
      .slice(1)
      .join("=") ?? ""
  );
}
export async function request<T>(
  path: string,
  method = "GET",
  body?: unknown,
): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`${import.meta.env.VITE_API_BASE_URL}${path}`, {
      method,
      credentials: "include",
      headers: {
        ...(body === undefined ? {} : { "Content-Type": "application/json" }),
        ...(method === "GET" ? {} : { "X-CSRF-Token": csrfToken() }),
      },
      ...(body === undefined ? {} : { body: JSON.stringify(body) }),
    });
  } catch {
    throw new ApiError(
      "Cannot reach QuizAI. Check that the backend is running.",
      0,
    );
  }
  if (!response.ok) {
    const payload = await response.json().catch(() => ({}));
    if (response.status === 401 && path !== "/auth/login")
      window.dispatchEvent(new Event("quizai-session-expired"));
    throw new ApiError(
      typeof payload.detail === "string"
        ? payload.detail
        : "Please check the form values and try again.",
      response.status,
    );
  }
  if (response.status === 204) return undefined as T;
  return response.json();
}
export async function downloadResults(query: string) {
  const response = await fetch(
    `${import.meta.env.VITE_API_BASE_URL}/results/export${query}`,
    { credentials: "include" },
  );
  if (!response.ok)
    throw new Error("Export failed. Check your access or narrow the filters.");
  const url = URL.createObjectURL(await response.blob());
  const a = document.createElement("a");
  a.href = url;
  a.download = "quizai-results.csv";
  a.click();
  URL.revokeObjectURL(url);
}
