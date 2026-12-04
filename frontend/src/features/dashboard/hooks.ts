import { useQuery } from "@tanstack/react-query";
import { api } from "../../api/client";
import { useAuth } from "../auth/context";
import type { StudentSession } from "../assessments/studentTypes";
import type { Membership } from "../academics/types";
export type StudentWorkspace = {
  sessions: StudentSession[];
  available_count: number;
  memberships: Membership[];
  subjects: {
    assignment_id: string;
    subject_id: string;
    name: string;
    teacher: string;
    classroom_id: string;
    classroom: string;
    academic_year: string;
    semester_id: string;
  }[];
  classroom_count: number;
  subject_count: number;
};
export function useStudentWorkspace() {
  const { user } = useAuth();
  return useQuery({
    queryKey: ["student-workspace", user?.id],
    queryFn: () => api<StudentWorkspace>("/student/workspace"),
    refetchInterval: 5000,
    refetchIntervalInBackground: false,
  });
}
