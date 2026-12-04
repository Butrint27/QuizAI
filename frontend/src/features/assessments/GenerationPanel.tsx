import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "../../api/client";
import { useAuth } from "../auth/context";
import { Button, Card, ErrorState } from "../../components/ui";
type Job = {
  id: string;
  status: string;
  attempts: number;
  completed_count: number;
  target_count: number;
  failure_code: string | null;
};
const active = ["queued", "loading", "generating", "validating"];
const failures: Record<string, string> = {
  inference_timeout:
    "The local model exceeded its time limit. Successful questions were saved. Retry or continue manually.",
  ollama_unreachable:
    "Ollama is not reachable. Start the existing local Ollama service, then retry.",
  model_unavailable:
    "The configured model is unavailable. Check the installed model and backend configuration.",
  invalid_model_output:
    "The model returned an invalid or duplicate question. Saved questions remain available; retry or add the remaining questions manually.",
  draft_changed:
    "The assessment changed during generation. Review the current questions before retrying.",
  interrupted_restart:
    "The API restarted during generation. Saved progress is preserved.",
  interrupted_shutdown:
    "Generation stopped with the API. Saved progress is preserved.",
};
export function GenerationPanel({
  quizId,
  locked,
  questionId,
}: {
  quizId: string;
  locked: boolean;
  questionId?: string;
}) {
  const { user } = useAuth();
  const cache = useQueryClient();
  const jobs = useQuery({
    queryKey: ["generation", user?.id, quizId],
    queryFn: () => api<Job[]>(`/quizzes/${quizId}/generation`),
    refetchInterval: (q) =>
      q.state.data?.some((j) => active.includes(j.status)) ? 1000 : 5000,
    refetchIntervalInBackground: false,
  });
  const mutation = useMutation({
    mutationFn: ({ path, body }: { path: string; body?: unknown }) =>
      api(path, "POST", body),
    onSuccess: () => {
      cache.invalidateQueries({ queryKey: ["generation"] });
      cache.invalidateQueries({ queryKey: ["quiz"] });
    },
  });
  const current = jobs.data?.[0];
  const running = jobs.data?.some((j) => active.includes(j.status));
  if (questionId)
    return (
      <>
        <ErrorState error={mutation.error} />
        <Button
          disabled={locked || running || mutation.isPending}
          onClick={() => {
            if (
              window.confirm(
                "Replace this draft question with a new unapproved AI question? Review and approve the replacement before publishing.",
              )
            )
              mutation.mutate({
                path: `/quizzes/${quizId}/generation`,
                body: { question_id: questionId },
              });
          }}
        >
          Regenerate question
        </Button>
      </>
    );
  return (
    <Card>
      <h2>Local AI question generation</h2>
      <p>
        English questions from your selected covered curriculum. One question at
        a time on the installed local model. Review every answer and explanation
        before approval.
      </p>
      <ErrorState error={jobs.error || mutation.error} />
      {current && (
        <div role="status" aria-live="polite">
          <p>
            <strong>{current.status}</strong> · {current.completed_count}/
            {current.target_count} questions saved · run {current.attempts}/3
          </p>
          {current.failure_code && (
            <p>
              {failures[current.failure_code] ??
                "Generation could not finish. Saved questions are preserved. Retry or continue manually."}
            </p>
          )}
        </div>
      )}
      <div className="actions">
        {!locked && !running && (
          <Button
            disabled={mutation.isPending}
            onClick={() =>
              mutation.mutate({
                path: `/quizzes/${quizId}/generation`,
                body: {},
              })
            }
          >
            Generate remaining questions
          </Button>
        )}
        {running && (
          <Button
            disabled={mutation.isPending}
            onClick={() =>
              mutation.mutate({ path: `/generation/${current!.id}/cancel` })
            }
          >
            Cancel generation
          </Button>
        )}
        {!locked &&
          current &&
          ["failed", "cancelled"].includes(current.status) &&
          current.attempts < 3 &&
          !running && (
            <Button
              disabled={mutation.isPending}
              onClick={() =>
                mutation.mutate({ path: `/generation/${current.id}/retry` })
              }
            >
              Retry saved generation job
            </Button>
          )}
      </div>
      {locked && (
        <p>
          Published content is locked. Duplicate the assessment to generate
          different questions.
        </p>
      )}
    </Card>
  );
}
