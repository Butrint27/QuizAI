export type Year = {
  id: string;
  name: string;
  starts_on: string;
  ends_on: string;
  is_active: boolean;
  can_manage: boolean;
};
export type Semester = {
  id: string;
  academic_year_id: string;
  number: number;
  starts_on: string;
  ends_on: string;
  is_active: boolean;
};
export type Classroom = {
  id: string;
  name: string;
  grade_level: number;
  academic_year_id: string;
  academic_year: string;
  owner_id: string;
  owner_name: string;
  is_owner: boolean;
  can_view: boolean;
  is_active: boolean;
  student_count: number;
};
export type Subject = {
  id: string;
  name: string;
  is_active: boolean;
  can_manage: boolean;
};
export type Assignment = {
  id: string;
  teacher_id: string;
  classroom_id: string;
  subject_id: string;
  academic_year_id: string;
  semester_id: string;
  classroom_name: string;
  subject_name: string;
  teacher_name: string;
  academic_year: string;
  semester_number: number;
  status: "pending" | "approved" | "rejected";
  is_active: boolean;
};
export type Catalog = {
  years: Year[];
  semesters: Semester[];
  classrooms: Classroom[];
  subjects: Subject[];
  assignments: Assignment[];
};
export type Membership = {
  id: string;
  student_id: string;
  classroom_id: string;
  academic_year_id: string;
  status: "pending" | "approved" | "rejected" | "withdrawn" | "transferred";
  kind: "enrollment" | "transfer";
  classroom_name: string;
  academic_year: string;
  grade_level: number;
  can_review?: boolean;
  can_manage?: boolean;
  student?: {
    id: string;
    first_name: string;
    last_name: string;
    email: string;
  };
};
