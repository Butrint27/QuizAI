export type SchoolClass = {
  id: string;
  name: string;
  grade_level: number;
  academic_year_id: string;
};
export type Subject = { id: string; name: string };
export type Assignment = {
  academic_year_name?: string;
  semester_name?: string;
  id: string;
  class_id: string;
  subject_id: string;
  academic_year_id: string;
  semester_id: string;
};
export type Enrollment = {
  id: string;
  class_id: string;
  status: string;
  student?: {
    id: string;
    first_name: string;
    last_name: string;
    email: string;
  };
};
export type AcademicContext = {
  assignments: Assignment[];
  enrollments: Enrollment[];
};
