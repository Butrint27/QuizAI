import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "../../api/client";
import { useAuth } from "../auth/context";
import {
  Button,
  Card,
  Dialog,
  Input,
  PageHeader,
  ErrorState,
  Loading,
} from "../../components/ui";
type Band = { minimum: string; letter: string; points: string };
type Scale = {
  id: string;
  name: string;
  thresholds: Band[];
  is_active: boolean;
  can_manage: boolean;
};
export function GradingPolicies() {
  const { user } = useAuth();
  const cache = useQueryClient();
  const [edit, setEdit] = useState<Scale | null>(null);
  const query = useQuery({
    queryKey: ["scales", user?.id],
    queryFn: () => api<Scale[]>("/grading/scales"),
  });
  const archive = useMutation({
    mutationFn: (id: string) => api(`/grading/scales/${id}/archive`, "POST"),
    onSuccess: () => cache.invalidateQueries({ queryKey: ["scales"] }),
  });
  return (
    <>
      <PageHeader
        title="Grading policies"
        description="Publication freezes the selected thresholds. Later policy edits do not change published results."
        action={
          <Button
            variant="primary"
            disabled={!query.data?.length}
            onClick={() =>
              setEdit({
                ...query.data![0],
                id: "",
                name: "My grading policy",
                can_manage: true,
              })
            }
          >
            Create policy from school default
          </Button>
        }
      />
      <ErrorState error={query.error || archive.error} />
      {query.isLoading ? (
        <Loading />
      ) : (
        <div className="cards">
          {query.data?.map((s) => (
            <Card key={s.id}>
              <h2>{s.name}</h2>
              <p>
                {!s.can_manage
                  ? "Shared school default"
                  : s.is_active
                    ? "Available for new assessments"
                    : "Archived"}
              </p>
              <div
                className="table-wrap"
                role="region"
                aria-label={s.name + " grade thresholds"}
                tabIndex={0}
              >
                <table>
                  <thead>
                    <tr>
                      <th>Minimum %</th>
                      <th>Letter</th>
                      <th>Grade points</th>
                    </tr>
                  </thead>
                  <tbody>
                    {s.thresholds.map((b) => (
                      <tr key={b.letter}>
                        <td>{b.minimum}</td>
                        <td>{b.letter}</td>
                        <td>{b.points}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              {s.can_manage && (
                <div className="actions">
                  <Button onClick={() => setEdit(s)}>Edit policy</Button>
                  {s.is_active && (
                    <Button
                      disabled={archive.isPending}
                      onClick={() => {
                        if (
                          window.confirm(
                            "Archive this policy for new assessments? Published snapshots remain unchanged.",
                          )
                        )
                          archive.mutate(s.id);
                      }}
                    >
                      Archive policy
                    </Button>
                  )}
                </div>
              )}
            </Card>
          ))}
        </div>
      )}
      {edit && <PolicyForm scale={edit} onClose={() => setEdit(null)} />}
    </>
  );
}
function PolicyForm({ scale, onClose }: { scale: Scale; onClose: () => void }) {
  const cache = useQueryClient();
  const [name, setName] = useState(scale.name);
  const [bands, setBands] = useState<Band[]>(
    scale.thresholds.map((b) => ({ ...b })),
  );
  const save = useMutation({
    mutationFn: () =>
      api(
        "/grading/scales" + (scale.id ? "/" + scale.id : ""),
        scale.id ? "PUT" : "POST",
        { name, thresholds: bands },
      ),
    onSuccess: () => {
      cache.invalidateQueries({ queryKey: ["scales"] });
      onClose();
    },
  });
  const valid =
    name.trim() &&
    bands.length >= 2 &&
    bands.length <= 30 &&
    bands.at(-1)?.minimum === "0" &&
    new Set(bands.map((b) => b.letter.trim())).size === bands.length &&
    bands.every(
      (b, i) =>
        b.letter.trim() &&
        b.minimum !== "" &&
        b.points !== "" &&
        Number.isFinite(Number(b.minimum)) &&
        Number(b.minimum) >= 0 &&
        Number(b.minimum) <= 100 &&
        Number(b.minimum) < (i ? Number(bands[i - 1].minimum) : 101) &&
        Number(b.points) >= 0 &&
        Number(b.points) <= 4,
    );
  const change = (index: number, key: keyof Band, value: string) =>
    setBands((old) =>
      old.map((b, i) => (i === index ? { ...b, [key]: value } : b)),
    );
  return (
    <Dialog
      title={scale.id ? "Edit grading policy" : "Create grading policy"}
      onClose={() => {
        if (!save.isPending) onClose();
      }}
    >
      <Input
        label="Policy name"
        value={name}
        onChange={(e) => setName(e.target.value)}
        maxLength={100}
      />
      <p>
        Highest threshold first, unique letter labels, grade points 0–4, final
        threshold 0%.
      </p>
      <div className="stack">
        {bands.map((b, i) => (
          <div className="form-grid" key={i}>
            <Input
              label={`Minimum percentage ${i + 1}`}
              type="number"
              min="0"
              max="100"
              step="0.01"
              value={b.minimum}
              onChange={(e) => change(i, "minimum", e.target.value)}
            />
            <Input
              label={`Letter ${i + 1}`}
              value={b.letter}
              onChange={(e) => change(i, "letter", e.target.value)}
            />
            <Input
              label={`Grade points ${i + 1}`}
              type="number"
              min="0"
              max="4"
              step="0.1"
              value={b.points}
              onChange={(e) => change(i, "points", e.target.value)}
            />
            <Button
              disabled={bands.length <= 2}
              onClick={() => setBands((old) => old.filter((_, n) => n !== i))}
            >
              Remove band {i + 1}
            </Button>
          </div>
        ))}
      </div>
      <div className="actions">
        <Button
          disabled={bands.length >= 30}
          onClick={() =>
            setBands((old) => [...old, { minimum: "", letter: "", points: "" }])
          }
        >
          Add band
        </Button>
        <Button
          variant="primary"
          disabled={!valid || save.isPending}
          onClick={() => save.mutate()}
        >
          Save grading policy
        </Button>
      </div>
      {!valid && (
        <p className="muted">
          Complete a valid descending scale ending at 0% before saving.
        </p>
      )}
      <ErrorState error={save.error} />
    </Dialog>
  );
}
