export type SystemStatus = {
  database: string;
  ollama: string;
  model: string;
  model_available: boolean;
  assessment_workflows: string;
};
export async function getStatus(): Promise<SystemStatus> {
  const response = await fetch(
    `${import.meta.env.VITE_API_BASE_URL}/system/status`,
  );
  if (!response.ok)
    throw new Error("The backend could not report service status.");
  return response.json();
}
