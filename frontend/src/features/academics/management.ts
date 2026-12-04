import { useQuery, type QueryClient } from "@tanstack/react-query";
import { request } from "../../lib/client";
export type Section =
  "years" | "semesters" | "classes" | "subjects" | "assignments";
export type AcademicRecord = {
  id: string;
  name?: string;
  is_active: boolean;
  can_edit: boolean;
  academic_year_id?: string;
  starts_on?: string;
  ends_on?: string;
  grade_level?: number;
  description?: string | null;
  semester_id?: string;
  class_id?: string;
  subject_id?: string;
  teacher_id?: string;
};
export type Management = Record<Section, AcademicRecord[]> & {
  counts: Record<Section | "chapters" | "topics" | "quizzes", number>;
  setup: Record<Section | "curriculum" | "quiz", boolean>;
};
export const sections: [Section | "students", string][] = [
  ["years", "Academic years"],
  ["semesters", "Semesters"],
  ["classes", "Classes"],
  ["subjects", "Subjects"],
  ["assignments", "Teaching assignments"],
  ["students", "Students"],
];
export const singular: Record<Section, string> = {
  years: "academic year",
  semesters: "semester",
  classes: "class",
  subjects: "subject",
  assignments: "teaching assignment",
};
export function useManagement(enabled = true) {
  return useQuery({
    queryKey: ["academic-management"],
    queryFn: () => request<Management>("/academics/management"),
    enabled,
  });
}
export async function refreshAcademics(cache: QueryClient) {
  await Promise.all(
    [
      "academic-management",
      "classes",
      "subjects",
      "context",
      "curriculum",
      "students",
      "enrollments",
      "registration-classes",
    ].map((key) => cache.invalidateQueries({ queryKey: [key] })),
  );
}
export function academicPayload(
  section: Section,
  form: FormData,
  year: string,
) {
  const active = form.get("is_active") === "on";
  if (section === "assignments")
    return {
      academic_year_id: year,
      semester_id: form.get("semester_id"),
      class_id: form.get("class_id"),
      subject_id: form.get("subject_id"),
      is_active: active,
    };
  return {
    name: String(form.get("name") ?? "").trim(),
    is_active: active,
    ...(["years", "semesters"].includes(section)
      ? { starts_on: form.get("starts_on"), ends_on: form.get("ends_on") }
      : {}),
    ...(["semesters", "classes"].includes(section)
      ? { academic_year_id: year }
      : {}),
    ...(section === "classes"
      ? { grade_level: Number(form.get("grade_level")) }
      : {}),
    ...(section === "subjects"
      ? { description: form.get("description") || null }
      : {}),
  };
}
