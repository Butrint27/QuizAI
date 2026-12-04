import { useEffect, useRef, useState } from "react";
import { NavLink, Link, useParams, useSearchParams } from "react-router-dom";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import {
  ErrorMessage,
  Empty,
  Loading,
  PageTitle,
} from "../../components/ui/Feedback";
import { request } from "../../lib/client";
import { useAuth } from "../../context/auth";
import { StudentsPage } from "./StudentsPage";
import {
  academicPayload,
  refreshAcademics,
  sections,
  singular,
  useManagement,
} from "./management";
import type { AcademicRecord, Management, Section } from "./management";

export function AcademicsPage() {
  const { section = "years" } = useParams();
  const query = useManagement();
  const [params] = useSearchParams();
  return (
    <>
      <PageTitle
        title="Academic management"
        description="Configure your academic workspace, then manage curriculum and assessments."
      />
      <nav className="management-tabs" aria-label="Academic management">
        {sections.map(([key, title]) => (
          <NavLink
            key={key}
            to={`/academics/${key}${params.toString() ? `?${params}` : ""}`}
            className={({ isActive }) =>
              `secondary ${isActive || section === key ? "selected" : ""}`
            }
          >
            {title}
          </NavLink>
        ))}
      </nav>
      {!sections.some(([key]) => key === section) ? (
        <Empty>
          Unknown academic management section. Choose a section above.
        </Empty>
      ) : query.isError ? (
        <div>
          <ErrorMessage
            error={
              new Error(
                `Could not load academic management data. ${query.error.message}`,
              )
            }
          />
          <button onClick={() => query.refetch()} disabled={query.isFetching}>
            Retry academic data
          </button>
        </div>
      ) : query.isLoading ? (
        <Loading />
      ) : section === "students" ? (
        <StudentsPage />
      ) : query.data ? (
        <ResourceWorkspace
          key={section}
          section={section as Section}
          data={query.data}
        />
      ) : null}
    </>
  );
}

function ResourceWorkspace({
  section,
  data,
}: {
  section: Section;
  data: Management;
}) {
  const cache = useQueryClient(),
    { user } = useAuth();
  const [params, setParams] = useSearchParams();
  const [editing, setEditing] = useState<AcademicRecord | null>(null);
  const formRef = useRef<HTMLFormElement>(null);
  useEffect(() => {
    if (editing)
      formRef.current
        ?.querySelector<HTMLElement>("input, select, textarea")
        ?.focus();
  }, [editing]);
  const [notice, setNotice] = useState("");
  const [formKey, setFormKey] = useState(0);
  const [validation, setValidation] = useState<unknown>(null);
  const year =
    editing?.academic_year_id ??
    params.get("year") ??
    data.years.find((y) => y.is_active)?.id ??
    "";
  const years = data.years.filter((y) => y.is_active || y.id === year);
  const terms = data.semesters.filter(
    (s) => s.academic_year_id === year && s.is_active,
  );
  const classes = data.classes.filter(
    (c) => c.academic_year_id === year && c.is_active,
  );
  const subjects = data.subjects.filter((s) => s.is_active);
  const save = useMutation({
    mutationFn: ({ body, id }: { body: unknown; id?: string }) =>
      request<AcademicRecord>(
        `/academics/${section}${id ? `/${id}` : ""}`,
        id ? "PUT" : "POST",
        body,
      ),
    onSuccess: async (record, variables) => {
      await refreshAcademics(cache);
      setNotice(
        `${singular[section]} ${variables.id ? "updated" : "created"}.`,
      );
      setEditing(null);
      setFormKey((value) => value + 1);
      setValidation(null);
      if (section === "years") setParams({ year: record.id });
    },
  });
  const archive = useMutation({
    mutationFn: (id: string) =>
      request(`/academics/${section}/${id}/archive`, "POST"),
    onSuccess: async () => {
      await refreshAcademics(cache);
      setNotice(
        `${singular[section]} archived. Historical records remain available.`,
      );
    },
  });
  const busy = save.isPending || archive.isPending;
  const needsYear = ["semesters", "classes", "assignments"].includes(section);
  const missing = [
    ...(needsYear && !years.length
      ? [["years", "Create an academic year"]]
      : []),
    ...(section === "assignments" && !terms.length
      ? [["semesters", "Create a semester in the selected year"]]
      : []),
    ...(section === "assignments" && !classes.length
      ? [["classes", "Create a class in the selected year"]]
      : []),
    ...(section === "assignments" && !subjects.length
      ? [["subjects", "Create a subject"]]
      : []),
  ];
  const rows = data[section].filter(
    (r) => !needsYear || !year || r.academic_year_id === year,
  );
  const name = (kind: Section, id?: string) =>
    data[kind].find((r) => r.id === id)?.name ?? "Unavailable";
  return (
    <>
      {notice && (
        <p role="status" className="notice">
          {notice}
        </p>
      )}
      <ErrorMessage error={validation || save.error || archive.error} />
      {needsYear && (
        <label>
          Academic year
          <select
            aria-label="Academic year"
            value={year}
            disabled={!!editing}
            onChange={(e) => {
              setEditing(null);
              setParams({ year: e.target.value });
            }}
          >
            <option value="" disabled>
              Select academic year
            </option>
            {years.map((y) => (
              <option key={y.id} value={y.id}>
                {y.name}
              </option>
            ))}
          </select>
        </label>
      )}
      {missing.length ? (
        <Empty>
          <p>
            Complete these prerequisites to manage{" "}
            {sections.find(([key]) => key === section)?.[1].toLowerCase()}:
          </p>
          <div className="actions">
            {missing.map(([key, label]) => (
              <Link
                className="secondary"
                key={key}
                to={`/academics/${key}${year ? `?year=${year}` : ""}`}
              >
                {label}
              </Link>
            ))}
          </div>
        </Empty>
      ) : (
        <form
          ref={formRef}
          key={`${editing?.id ?? "new"}:${year}:${formKey}`}
          className="panel"
          aria-label={`${editing ? "Edit" : "Create"} ${singular[section]}`}
          onSubmit={(e) => {
            e.preventDefault();
            const form = e.currentTarget;
            const fields = new FormData(form);
            if (
              ["years", "semesters"].includes(section) &&
              String(fields.get("ends_on")) <= String(fields.get("starts_on"))
            ) {
              setValidation(new Error("End date must follow start date."));
              return;
            }
            save.mutate(
              { body: academicPayload(section, fields, year), id: editing?.id },
              { onSuccess: () => form.reset() },
            );
          }}
        >
          <h2>
            {editing ? "Edit" : "Create"} {singular[section]}
          </h2>
          <p className="muted">
            {section === "assignments"
              ? "Associate your class and subject with the selected semester. Teacher access is limited to this permitted workspace."
              : "Names must be unique within their academic context. Existing history is preserved."}
          </p>
          {section !== "assignments" && (
            <label>
              Name
              <input
                name="name"
                required
                maxLength={section === "subjects" ? 100 : 50}
                defaultValue={editing?.name}
              />
            </label>
          )}
          {["years", "semesters"].includes(section) && (
            <div className="form-grid">
              <label>
                Start date
                <input
                  name="starts_on"
                  type="date"
                  required
                  defaultValue={editing?.starts_on}
                />
              </label>
              <label>
                End date
                <input
                  name="ends_on"
                  type="date"
                  required
                  defaultValue={editing?.ends_on}
                />
              </label>
            </div>
          )}
          {section === "classes" && (
            <label>
              Grade level
              <input
                name="grade_level"
                type="number"
                min="9"
                max="12"
                required
                defaultValue={editing?.grade_level ?? 10}
              />
            </label>
          )}
          {section === "subjects" && (
            <label>
              Description
              <textarea
                name="description"
                maxLength={4000}
                defaultValue={editing?.description ?? ""}
              />
            </label>
          )}
          {section === "assignments" && (
            <>
              <div className="form-grid">
                <label>
                  Semester
                  <select
                    key={`semester:${year}:${editing?.id}`}
                    name="semester_id"
                    required
                    defaultValue={editing?.semester_id ?? ""}
                  >
                    <option value="" disabled>
                      Select semester
                    </option>
                    {terms.map((r) => (
                      <option key={r.id} value={r.id}>
                        {r.name}
                      </option>
                    ))}
                  </select>
                </label>
                <label>
                  Class
                  <select
                    key={`class:${year}:${editing?.id}`}
                    name="class_id"
                    required
                    defaultValue={editing?.class_id ?? ""}
                  >
                    <option value="" disabled>
                      Select class
                    </option>
                    {classes.map((r) => (
                      <option key={r.id} value={r.id}>
                        {r.name}
                      </option>
                    ))}
                  </select>
                </label>
                <label>
                  Subject
                  <select
                    name="subject_id"
                    required
                    defaultValue={editing?.subject_id ?? ""}
                  >
                    <option value="" disabled>
                      Select subject
                    </option>
                    {subjects.map((r) => (
                      <option key={r.id} value={r.id}>
                        {r.name}
                      </option>
                    ))}
                  </select>
                </label>
                <label>
                  Teacher
                  <input
                    value={`${user?.first_name ?? ""} ${user?.last_name ?? ""} (you)`}
                    readOnly
                  />
                </label>
              </div>
            </>
          )}
          <label className="checkbox">
            <input
              name="is_active"
              type="checkbox"
              defaultChecked={editing?.is_active ?? true}
            />
            Active
          </label>
          <div className="actions">
            <button className="primary" disabled={busy}>
              {busy
                ? "Saving…"
                : editing
                  ? "Save changes"
                  : `Create ${singular[section]}`}
            </button>
            {editing && (
              <button type="button" onClick={() => setEditing(null)}>
                Cancel editing
              </button>
            )}
          </div>
        </form>
      )}
      {!rows.length ? (
        <Empty>
          No {sections.find(([key]) => key === section)?.[1].toLowerCase()} yet.
          Use the form above to get started.
        </Empty>
      ) : (
        <div
          className="table-wrap"
          role="region"
          aria-label={sections.find(([key]) => key === section)?.[1]}
          tabIndex={0}
        >
          <table>
            <thead>
              <tr>
                <th>
                  {section === "assignments" ? "Class / subject" : "Name"}
                </th>
                <th>Details</th>
                <th>Status</th>
                <th>Actions</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((r) => (
                <tr key={r.id}>
                  <td>
                    {section === "assignments" ? (
                      <>
                        {name("classes", r.class_id)}
                        <small>{name("subjects", r.subject_id)}</small>
                      </>
                    ) : (
                      r.name
                    )}
                  </td>
                  <td>
                    {section === "assignments"
                      ? name("semesters", r.semester_id)
                      : section === "classes"
                        ? `Grade ${r.grade_level}`
                        : r.starts_on
                          ? `${r.starts_on} – ${r.ends_on}`
                          : r.description || "—"}
                  </td>
                  <td>
                    {r.is_active ? "Active" : "Archived"}
                    {!r.can_edit && (
                      <small>Shared legacy record · read only</small>
                    )}
                  </td>
                  <td>
                    <div className="actions">
                      {r.can_edit && (
                        <>
                          <button
                            disabled={busy}
                            onClick={() => {
                              setEditing(r);
                              setNotice("");
                            }}
                          >
                            Edit {singular[section]}
                          </button>
                          {r.is_active && (
                            <button
                              disabled={busy}
                              onClick={() => {
                                if (
                                  window.confirm(
                                    `Archive this ${singular[section]}? Historical records will be preserved.`,
                                  )
                                )
                                  archive.mutate(r.id);
                              }}
                            >
                              Archive
                            </button>
                          )}
                        </>
                      )}
                      {section === "classes" && (
                        <Link to={`/academics/students?class=${r.id}`}>
                          View members
                        </Link>
                      )}
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </>
  );
}
