import { expect, it, vi } from "vitest";
import { QueryClient } from "@tanstack/react-query";
import { academicPayload, refreshAcademics } from "./management";
it.each([
  [
    "years",
    { name: "2026–2027", starts_on: "2026-09-01", ends_on: "2027-06-30" },
    {
      name: "2026–2027",
      starts_on: "2026-09-01",
      ends_on: "2027-06-30",
      is_active: true,
    },
  ],
  [
    "semesters",
    { name: "First semester", starts_on: "2026-09-01", ends_on: "2027-01-31" },
    {
      name: "First semester",
      academic_year_id: "year",
      starts_on: "2026-09-01",
      ends_on: "2027-01-31",
      is_active: true,
    },
  ],
  [
    "classes",
    { name: "A1", grade_level: "10" },
    { name: "A1", grade_level: 10, academic_year_id: "year", is_active: true },
  ],
  [
    "subjects",
    { name: "History", description: "" },
    { name: "History", description: null, is_active: true },
  ],
  [
    "assignments",
    {
      semester_id: "term",
      class_id: "class",
      subject_id: "subject",
      teacher_id: "not-permitted",
    },
    {
      academic_year_id: "year",
      semester_id: "term",
      class_id: "class",
      subject_id: "subject",
      is_active: true,
    },
  ],
] as const)(
  "constructs the %s API contract without granting arbitrary ownership",
  (section, values, expected) => {
    const form = new FormData();
    Object.entries(values).forEach(([k, v]) => form.set(k, v));
    form.set("is_active", "on");
    form.set("created_by_id", "not-permitted");
    expect(academicPayload(section, form, "year")).toEqual(expected);
  },
);
it("invalidates dependent academic dropdowns, statistics, curriculum and student queries", async () => {
  const cache = new QueryClient();
  const invalidate = vi.spyOn(cache, "invalidateQueries").mockResolvedValue();
  await refreshAcademics(cache);
  for (const key of [
    "classes",
    "subjects",
    "context",
    "academic-management",
    "curriculum",
    "students",
    "registration-classes",
  ])
    expect(invalidate).toHaveBeenCalledWith({ queryKey: [key] });
});
