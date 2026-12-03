export type GenerationJobStatus = {
  id: string;
  status: string;
  retry_count: number;
  failure_code: string | null;
  completed_questions: number;
  requested_questions: number;
  last_batch_error?: string | null;
};
export function GenerationProgress({
  job,
  busy,
  onRetry,
}: {
  job?: GenerationJobStatus;
  busy: boolean;
  onRetry: (id: string) => void;
}) {
  if (!job) return null;
  const running = job.status === "running" || job.status === "pending";
  const failed = job.status === "failed";
  if (!running && !failed) return null;
  const timedOut = ["ollama_timeout", "model_load_timeout"].includes(
    job.last_batch_error ?? "",
  );
  return (
    <div
      className={failed ? "error" : "notice"}
      role={failed ? "alert" : "status"}
    >
      <p>
        {running
          ? "Local AI generation is queued or running. You can leave this page and return."
          : timedOut
            ? "Local AI timed out. Successful batches remain saved."
            : "Generation stopped after bounded retries. Successful batches remain saved."}
      </p>
      <p>
        {job.completed_questions} of {job.requested_questions} questions
        validated and saved.
      </p>
      <progress value={job.completed_questions} max={job.requested_questions} />
      {failed && (
        <button disabled={busy} onClick={() => onRetry(job.id)}>
          Resume saved generation
        </button>
      )}
    </div>
  );
}
