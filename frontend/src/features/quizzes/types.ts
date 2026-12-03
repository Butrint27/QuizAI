export type Quiz = {
  id: string;
  title: string;
  class_id: string;
  subject_id: string;
  status: string;
  question_count: number;
  max_points: string;
  opens_at: string | null;
  closes_at: string | null;
  published_at: string | null;
  difficulty: string;
  language: string;
  draft_revision: number;
  attempt_id?: string | null;
};
export type Option = {
  id: string;
  text: string;
  position: number;
  is_correct?: boolean;
};
export type Question = {
  id: string;
  text: string;
  position: number;
  explanation?: string;
  difficulty?: string;
  is_approved?: boolean;
  chapter_id?: string;
  topic_id?: string | null;
  chapter_title?: string;
  topic_title?: string;
  options: Option[];
};
export type QuizScope = {
  chapter_id: string;
  topic_id: string | null;
  chapter_title: string;
  topic_title: string | null;
};
export type QuizDetail = Quiz & { questions: Question[]; scope: QuizScope[] };
