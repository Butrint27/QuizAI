import { useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { api } from "../../api/client";
import { useCatalog } from "./hooks";
import {
  Button,
  Card,
  PageHeader,
  Loading,
  ErrorState,
  Dialog,
} from "../../components/ui";
import { ResourceForm } from "../../components/ui/ResourceForm";
import type { Field } from "../../components/ui/ResourceForm";
export function AcademicSettings() {
  const catalog = useCatalog();
  const cache = useQueryClient();
  const [editor, setEditor] = useState<{
    title: string;
    path: string;
    fields: Field[];
    method?: string;
  } | null>(null);
  const [archive, setArchive] = useState<{ kind: string; id: string } | null>(
    null,
  );
  const remove = useMutation({
    mutationFn: () =>
      api(`/academics/${archive!.kind}/${archive!.id}/archive`, "POST"),
    onSuccess: () => {
      setArchive(null);
      cache.invalidateQueries({ queryKey: ["catalog"] });
    },
  });
  if (catalog.isLoading) return <Loading />;
  if (!catalog.data)
    return <ErrorState error={catalog.error} retry={() => catalog.refetch()} />;
  const d = catalog.data;
  return (
    <>
      <PageHeader
        title="Academic settings"
        description="Shared years and subjects. Two semesters are created with each year; managers can adjust the dates."
      />
      <ErrorState error={catalog.error || remove.error} />
      <div className="stack">
        <Card>
          <div className="actions between">
            <h2>Academic years</h2>
            <Button
              variant="primary"
              onClick={() =>
                setEditor({
                  title: "Create academic year",
                  path: "/academics/years",
                  fields: [
                    { name: "name", label: "Academic year name" },
                    { name: "starts_on", label: "Start date", type: "date" },
                    { name: "ends_on", label: "End date", type: "date" },
                  ],
                })
              }
            >
              Create academic year
            </Button>
          </div>
          {d.years.map((y) => (
            <div key={y.id}>
              <h3>
                {y.name} {!y.is_active && "(archived)"}
              </h3>
              <p>
                {y.starts_on} – {y.ends_on}
              </p>
              {y.can_manage && (
                <div className="actions">
                  <Button
                    onClick={() =>
                      setEditor({
                        title: "Edit academic year",
                        path: `/academics/years/${y.id}`,
                        method: "PUT",
                        fields: [
                          {
                            name: "name",
                            label: "Academic year name",
                            value: y.name,
                          },
                          {
                            name: "starts_on",
                            label: "Start date",
                            type: "date",
                            value: y.starts_on,
                          },
                          {
                            name: "ends_on",
                            label: "End date",
                            type: "date",
                            value: y.ends_on,
                          },
                        ],
                      })
                    }
                  >
                    Edit year
                  </Button>
                  <Button
                    onClick={() => setArchive({ kind: "years", id: y.id })}
                  >
                    Archive year
                  </Button>
                </div>
              )}
              {d.semesters
                .filter((s) => s.academic_year_id === y.id)
                .map((s) => (
                  <p key={s.id}>
                    Semester {s.number} · {s.starts_on} – {s.ends_on}{" "}
                    {y.can_manage && (
                      <>
                        <Button
                          onClick={() =>
                            setEditor({
                              title: `Edit semester ${s.number}`,
                              path: `/academics/semesters/${s.id}`,
                              method: "PUT",
                              fields: [
                                {
                                  name: "starts_on",
                                  label: "Start date",
                                  type: "date",
                                  value: s.starts_on,
                                },
                                {
                                  name: "ends_on",
                                  label: "End date",
                                  type: "date",
                                  value: s.ends_on,
                                },
                              ],
                            })
                          }
                        >
                          Edit dates
                        </Button>
                        <Button
                          disabled={!s.is_active}
                          onClick={() =>
                            setArchive({ kind: "semesters", id: s.id })
                          }
                        >
                          Archive semester
                        </Button>
                      </>
                    )}
                  </p>
                ))}
            </div>
          ))}
        </Card>
        <Card>
          <div className="actions between">
            <h2>Shared subjects</h2>
            <Button
              onClick={() =>
                setEditor({
                  title: "Create subject",
                  path: "/academics/subjects",
                  fields: [{ name: "name", label: "Subject name" }],
                })
              }
            >
              Create subject
            </Button>
          </div>
          {d.subjects.map((s) => (
            <div className="actions between" key={s.id}>
              <p>
                {s.name} {!s.is_active && "(archived)"}
              </p>
              {s.can_manage && (
                <div className="actions">
                  <Button
                    onClick={() =>
                      setEditor({
                        title: "Edit subject",
                        path: `/academics/subjects/${s.id}`,
                        method: "PUT",
                        fields: [
                          {
                            name: "name",
                            label: "Subject name",
                            value: s.name,
                          },
                        ],
                      })
                    }
                  >
                    Edit {s.name}
                  </Button>
                  <Button
                    onClick={() => setArchive({ kind: "subjects", id: s.id })}
                  >
                    Archive {s.name}
                  </Button>
                </div>
              )}
            </div>
          ))}
        </Card>
      </div>
      {editor && <ResourceForm {...editor} onClose={() => setEditor(null)} />}
      {archive && (
        <Dialog
          title="Archive shared resource?"
          onClose={() => setArchive(null)}
        >
          <p>History is retained. Active dependencies may prevent archiving.</p>
          <ErrorState error={remove.error} />
          <Button
            variant="danger"
            disabled={remove.isPending}
            onClick={() => remove.mutate()}
          >
            Confirm archive
          </Button>
        </Dialog>
      )}
    </>
  );
}
