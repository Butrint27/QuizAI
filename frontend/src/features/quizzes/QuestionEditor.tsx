import type { Question, QuizScope } from "./types";
export function QuestionEditor({
  question,
  scope = [],
  locked,
  busy,
  onSave,
  onRegenerate,
  onDelete,
  onMove,
}: {
  question: Question;
  scope?: QuizScope[];
  locked: boolean;
  busy: boolean;
  onSave: (body: unknown) => void;
  onRegenerate: () => void;
  onDelete: () => void;
  onMove: (direction: number) => void;
}) {
  return (
    <article className="panel question-editor">
      <div className="section-heading">
        <h2>Question {question.position + 1}</h2>
        <span className="status-badge">
          {question.is_approved ? "Approved" : "Review needed"}
        </span>
      </div>
      <p className="muted">
        {question.chapter_title}
        {question.topic_title && ` · ${question.topic_title}`}
      </p>
      <form
        onSubmit={(e) => {
          e.preventDefault();
          const f = new FormData(e.currentTarget);
          onSave({
            ...(f.get("scope")
              ? {
                  chapter_id: String(f.get("scope")).split("|")[0],
                  topic_id: String(f.get("scope")).split("|")[1] || null,
                }
              : {}),
            text: f.get("text"),
            explanation: f.get("explanation"),
            difficulty: f.get("difficulty"),
            options: [0, 1, 2, 3].map((i) => f.get(`option${i}`)),
            correct_answer_index: Number(f.get("correct")),
            is_approved: f.get("approved") === "on",
          });
        }}
      >
        <fieldset disabled={locked || busy}>
          {scope.length > 0 && (
            <label>
              Chapter & topic
              <select
                name="scope"
                defaultValue={`${question.chapter_id}|${question.topic_id ?? ""}`}
              >
                {scope.map((item) => (
                  <option
                    key={`${item.chapter_id}|${item.topic_id ?? ""}`}
                    value={`${item.chapter_id}|${item.topic_id ?? ""}`}
                  >
                    {item.chapter_title}
                    {item.topic_title ? ` · ${item.topic_title}` : ""}
                  </option>
                ))}
              </select>
            </label>
          )}
          <label>
            Question
            <textarea
              name="text"
              required
              defaultValue={question.text}
              maxLength={2000}
            />
          </label>
          <div className="form-grid">
            {question.options.map((o, i) => (
              <label key={o.id}>
                Option {String.fromCharCode(65 + i)}
                <textarea
                  rows={3}
                  name={`option${i}`}
                  required
                  defaultValue={o.text}
                  maxLength={1000}
                />
              </label>
            ))}
          </div>
          <div className="form-grid">
            <label>
              Correct option
              <select
                name="correct"
                defaultValue={question.options.findIndex((o) => o.is_correct)}
              >
                {question.options.map((o, i) => (
                  <option value={i} key={o.id}>
                    {String.fromCharCode(65 + i)}
                  </option>
                ))}
              </select>
            </label>
            <label>
              Difficulty
              <select name="difficulty" defaultValue={question.difficulty}>
                <option value="easy">Easy</option>
                <option value="medium">Medium</option>
                <option value="hard">Hard</option>
              </select>
            </label>
          </div>
          <label>
            Explanation
            <textarea
              name="explanation"
              required
              defaultValue={question.explanation}
              maxLength={4000}
            />
          </label>
          <label className="checkbox">
            <input
              name="approved"
              type="checkbox"
              defaultChecked={question.is_approved}
            />
            I reviewed and approve this question.
          </label>
          {!locked && (
            <div className="actions">
              <button className="primary">Save question</button>
              <button type="button" onClick={onRegenerate}>
                Regenerate
              </button>
              <button
                type="button"
                onClick={() => onMove(-1)}
                disabled={question.position === 0}
              >
                Move up
              </button>
              <button type="button" onClick={() => onMove(1)}>
                Move down
              </button>
              <button className="danger" type="button" onClick={onDelete}>
                Delete
              </button>
            </div>
          )}
        </fieldset>
      </form>
    </article>
  );
}
