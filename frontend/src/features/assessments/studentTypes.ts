import type { Session } from "./types";
export type Grade = {
  earned_points: string;
  max_points: string;
  percentage: string;
  letter_grade: string;
  grade_points?: string;
  correct_count?: number;
  incorrect_count?: number;
  unanswered_count?: number;
};
export type StudentSession = Session & {
  group:
    | "available"
    | "upcoming"
    | "in_progress"
    | "completed"
    | "missing"
    | "unavailable"
    | "cancelled"
    | "excused";
  attempt_id: string | null;
  can_enter: boolean;
  can_resume: boolean;
  access_reason: string | null;
  grade: Grade | null;
};
export type SavedAnswer = {
  question_id: string;
  option_id: "A" | "B" | "C" | "D" | null;
  revision: number;
};
export type Attempt = {
  id: string;
  session: Session;
  status: "in_progress" | "submitted" | "finalized";
  started_at: string;
  deadline_at: string;
  server_now: string;
  can_answer: boolean;
  questions: {
    id: string;
    text: string;
    options: { id: "A" | "B" | "C" | "D"; text: string }[];
  }[];
  answers: SavedAnswer[];
};
export type Result = {
  effective_grade?: Grade | null;
  excused?: boolean;
  corrections?: {
    created_at: string;
    reason: string;
    feedback: string;
    earned_points: string | null;
    excused: boolean;
  }[];
  status: "released" | "pending" | "not_submitted";
  attempt_id?: string;
  release_condition?: string;
  session?: Session;
  submitted_at?: string;
  grade?: Grade;
  questions?: {
    question_id: string;
    text: string;
    options: { id: string; text: string }[];
    selected_option: string | null;
    correct_option: string;
    outcome: "correct" | "incorrect" | "unanswered";
    earned_points: string;
    max_points: string;
    explanation: string;
    curriculum: string;
  }[];
  grading_policy?: { minimum: string; letter: string; points: string }[];
};
