export type Option = { id: "A" | "B" | "C" | "D"; text: string };
export type Question = {
  id: string;
  scope_id: string;
  text: string;
  options: Option[];
  correct_option: "A" | "B" | "C" | "D";
  explanation: string;
  difficulty: "easy" | "medium" | "hard";
  approved: boolean;
  position: number;
};
export type Scope = {
  id: string;
  chapter_title: string;
  topic_title: string | null;
};
export type Session = {
  configured_duration_minutes: number;
  id: string;
  quiz_id: string;
  title: string;
  assessment_type: string;
  question_count: number;
  max_points: string;
  opens_at: string;
  closes_at: string;
  status:
    "upcoming" | "active" | "finalizing" | "closed" | "cancelled" | "archived";
  server_now: string;
  source_session_id: string | null;
  counts_for_credit: boolean;
  timezone: string;
  classroom_id: string;
  classroom_name: string;
  subject_id: string;
  subject_name: string;
  teacher_name: string;
  teacher_id: string;
  academic_year: string;
  semester_number: number;
};
export type Quiz = {
  timezone: string;
  server_now: string;
  id: string;
  title: string;
  description: string;
  assessment_type: "practice" | "quiz" | "test" | "midterm" | "final";
  difficulty: "easy" | "medium" | "hard" | "mixed";
  question_count: number;
  max_points: string;
  duration_minutes: number;
  grading_scale_id: string;
  status: string;
  revision: number;
  classroom_id: string;
  classroom_name: string;
  subject_id: string;
  subject_name: string;
  semester_id: string;
  academic_year_id: string;
  academic_year: string;
  sessions: Session[];
};
export type QuizDetail = Quiz & {
  scope: Scope[];
  questions: Question[];
  eligible_count: number;
  content_locked: boolean;
};
export type Scale = {
  id: string;
  name: string;
  is_active: boolean;
  can_manage: boolean;
  thresholds: { minimum: string; letter: string; points: string }[];
};
