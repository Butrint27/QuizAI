export type Topic = {
  id: string;
  title: string;
  description: string | null;
  position: number;
};
export type Chapter = Topic & { topics: Topic[] };
export type Progress = {
  chapter_id: string;
  topic_id: string | null;
  is_completed: boolean;
  completed_at: string | null;
};
export type Curriculum = { chapters: Chapter[]; progress: Progress[] };
