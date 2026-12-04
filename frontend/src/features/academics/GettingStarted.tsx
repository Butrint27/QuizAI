import { Link } from "react-router-dom";
import { useManagement } from "./management";
const setupSteps = [
  ["years", "Configure an academic year", "/academics/years"],
  ["semesters", "Configure a semester", "/academics/semesters"],
  ["classes", "Create a class", "/academics/classes"],
  ["subjects", "Create a subject", "/academics/subjects"],
  ["assignments", "Create a teaching assignment", "/academics/assignments"],
  ["curriculum", "Add and complete chapters and topics", "/curriculum"],
  ["quiz", "Create your first quiz", "/quizzes/new"],
] as const;
export function GettingStarted() {
  const management = useManagement();
  return (
    <>
      <div className="actions" aria-label="Teacher quick actions">
        {[
          ["Create class", "/academics/classes"],
          ["Create subject", "/academics/subjects"],
          ["Configure teaching assignment", "/academics/assignments"],
          ["Manage students", "/academics/students"],
          ["Configure curriculum", "/curriculum"],
        ].map(([label, path]) => (
          <Link className="secondary" key={path} to={path}>
            {label}
          </Link>
        ))}
      </div>
      {management.data &&
        !Object.values(management.data.setup).every(Boolean) && (
          <section
            className="panel setup-checklist"
            aria-label="Getting started"
          >
            <h2>Get your classroom ready</h2>
            <p className="muted">
              Complete each step through your academic workspace. Progress
              reflects your saved records.
            </p>
            <ol>
              {setupSteps.map(([key, label, path]) => (
                <li key={key}>
                  <span
                    className={`status-badge ${management.data.setup[key] ? "success" : ""}`}
                  >
                    {management.data.setup[key] ? "Complete" : "Next step"}
                  </span>
                  <Link to={path}>{label}</Link>
                </li>
              ))}
            </ol>
          </section>
        )}
    </>
  );
}
