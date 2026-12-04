import { useState } from "react";
import { useForm } from "react-hook-form";
import { z } from "zod";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { api } from "../../api/client";
import { Button, Input, Select, ErrorState, Dialog } from "./index";
export type Field = {
  name: string;
  label: string;
  type?: "text" | "date" | "number" | "select";
  options?: { value: string; label: string }[];
  value?: string;
  min?: number;
  max?: number;
  step?: number;
  optional?: boolean;
};
export function ResourceForm({
  title,
  path,
  fields,
  method = "POST",
  onClose,
  onSuccess,
}: {
  title: string;
  path: string;
  fields: Field[];
  method?: string;
  onClose: () => void;
  onSuccess?: () => void;
}) {
  const cache = useQueryClient();
  const [error, setError] = useState<unknown>(null);
  const form = useForm<Record<string, string>>({
    defaultValues: Object.fromEntries(
      fields.map((f) => [f.name, f.value ?? ""]),
    ),
  });
  const save = useMutation({
    mutationFn: (body: unknown) => api(path, method, body),
    onSuccess: async () => {
      await cache.invalidateQueries({ queryKey: ["catalog"] });
      onSuccess?.();
      onClose();
    },
  });
  const schema = z.object(
    Object.fromEntries(
      fields.map((f) => [
        f.name,
        f.optional
          ? z.string()
          : z.string().trim().min(1, `${f.label} is required.`),
      ]),
    ),
  );
  return (
    <Dialog
      title={title}
      onClose={() => {
        if (!save.isPending) onClose();
      }}
    >
      <ErrorState error={save.error || error} />
      <form
        className="stack"
        onSubmit={form.handleSubmit((values) => {
          const parsed = schema.safeParse(values);
          if (!parsed.success) {
            setError(new Error(parsed.error.issues[0].message));
            return;
          }
          setError(null);
          save.mutate(
            Object.fromEntries(
              fields.map((f) => [
                f.name,
                f.type === "number" ? Number(values[f.name]) : values[f.name],
              ]),
            ),
          );
        })}
      >
        {fields.map((f) =>
          f.type === "select" ? (
            <Select
              key={f.name}
              label={f.label}
              required={!f.optional}
              {...form.register(f.name)}
            >
              <option value="">Choose…</option>
              {f.options?.map((o) => (
                <option key={o.value} value={o.value}>
                  {o.label}
                </option>
              ))}
            </Select>
          ) : (
            <Input
              key={f.name}
              label={f.label}
              type={f.type ?? "text"}
              min={f.min}
              max={f.max}
              step={f.step}
              required={!f.optional}
              {...form.register(f.name)}
            />
          ),
        )}
        <div className="actions">
          <Button variant="primary" disabled={save.isPending}>
            {save.isPending ? "Saving…" : "Save"}
          </Button>
          <Button type="button" onClick={onClose} disabled={save.isPending}>
            Cancel
          </Button>
        </div>
      </form>
    </Dialog>
  );
}
