import type { Curriculum } from "../curriculum/types";
export function CurriculumSelection({
  data,
  chapters,
  topics,
  onChapters,
  onTopics,
}: {
  data: Curriculum;
  chapters: string[];
  topics: string[];
  onChapters: (v: string[]) => void;
  onTopics: (v: string[]) => void;
}) {
  return (
    <>
      {data.chapters
        .filter((c) => c.is_active)
        .map((c) => (
          <section key={c.id} style={{ marginBottom: 20 }}>
            <label className="checkbox">
              <input
                type="checkbox"
                checked={chapters.includes(c.id)}
                disabled={!c.covered}
                onChange={(e) => {
                  onChapters(
                    e.target.checked
                      ? [...chapters, c.id]
                      : chapters.filter((id) => id !== c.id),
                  );
                  onTopics(
                    topics.filter((id) => !c.topics.some((t) => t.id === id)),
                  );
                }}
              />
              {c.title}
              {!c.covered && <small>Choose individual covered topics</small>}
            </label>
            <div style={{ paddingLeft: 28, marginTop: 12 }}>
              {c.topics
                .filter((t) => t.is_active)
                .map((t) => (
                  <label className="checkbox" key={t.id}>
                    <input
                      type="checkbox"
                      checked={topics.includes(t.id)}
                      disabled={
                        chapters.includes(c.id) || (!t.covered && !c.covered)
                      }
                      onChange={(e) =>
                        onTopics(
                          e.target.checked
                            ? [...topics, t.id]
                            : topics.filter((id) => id !== t.id),
                        )
                      }
                    />
                    {t.title}
                  </label>
                ))}
            </div>
          </section>
        ))}
    </>
  );
}
