import type { Question } from "./types";
export function questionPayload(question: Question, approved = false) {
  return {
    text: question.text,
    explanation: question.explanation,
    difficulty: question.difficulty,
    options: question.options.map((o) => o.text),
    correct_answer_index: question.options.findIndex((o) => o.is_correct),
    is_approved: approved,
  };
}
