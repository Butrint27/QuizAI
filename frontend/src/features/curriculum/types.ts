import type { Assignment } from "../academics/types";
export type Topic = {
  id: string;
  chapter_id: string;
  title: string;
  covered: boolean;
  is_active: boolean;
};
export type Chapter = {
  id: string;
  title: string;
  covered: boolean;
  is_active: boolean;
  topics: Topic[];
};
export type Curriculum = { assignment: Assignment; chapters: Chapter[] };
