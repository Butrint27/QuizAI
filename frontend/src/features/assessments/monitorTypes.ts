import type { Session } from "./types";
import type { Grade } from "./studentTypes";
export type Monitor = Session & {
  eligible_count: number;
  current_eligible_count: number;
  not_started: number;
  participating: number;
  submitted_count: number;
  participants: {
    id: string;
    student_id: string;
    student_name: string;
    currently_eligible: boolean;
    status: string;
    attempt_id: string | null;
    grade: Grade | null;
  }[];
};
