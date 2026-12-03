import { Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import {
  BookOpen,
  Check,
  Database,
  GraduationCap,
  Layers,
  LayoutDashboard,
  RefreshCw,
  Server,
  ShieldCheck,
  Sparkles,
} from "lucide-react";
import { getStatus } from "../../lib/api";
export function SystemPage() {
  const status = useQuery({
    queryKey: ["system"],
    queryFn: getStatus,
    refetchInterval: 30000,
  });
  const data = status.data;
  return (
    <div className="shell">
      <aside>
        <a className="brand" href="/dashboard">
          Quiz<span>AI.</span>
        </a>
        <div className="workspace">ACADEMIC WORKSPACE</div>
        <div className="nav active">
          <LayoutDashboard size={19} /> Project setup
        </div>
        <Link className="nav" to="/curriculum">
          <BookOpen size={19} />
          Curriculum
        </Link>
        <Link className="nav" to="/dashboard">
          <Layers size={19} />
          Assessments
        </Link>
        <div className="sidebar-bottom">
          <GraduationCap />
          <p>
            Education meets
            <br />
            artificial intelligence.
          </p>
          <span>Local-first learning</span>
        </div>
      </aside>
      <main>
        <header>
          <span>
            Workspace / <b>Project setup</b>
          </span>
          <div className="local">
            <ShieldCheck size={16} /> Local environment
          </div>
        </header>
        <section>
          <div className="eyebrow">LET’S GET YOUR CLASSROOM READY</div>
          <h1>
            A thoughtful start.
            <br />
            <span>A smarter assessment.</span>
          </h1>
          <p className="intro">
            Generate curriculum-specific questions with local AI, review every
            detail,
            <br className="desktop" /> and give students a fair, focused
            assessment experience.
          </p>
          <div className="setup-banner">
            <div className="icon">
              <Sparkles />
            </div>
            <div>
              <h2>Your QuizAI foundation</h2>
              <p>
                Local-first academic assessment. Sign in to manage your academic
                workflow. Full acceptance verification remains pending.
              </p>
            </div>
            <span className="pill">Environment diagnostics</span>
          </div>
          <div className="section-heading">
            <div>
              <h2>Environment overview</h2>
              <p>Live connection checks from your FastAPI backend.</p>
            </div>
            <button
              disabled={status.isFetching}
              onClick={() => status.refetch()}
            >
              <RefreshCw size={16} /> Refresh status
            </button>
          </div>
          {status.isError && (
            <div role="alert" className="error">
              Cannot reach the backend. Start FastAPI on localhost:8000, then
              refresh.
            </div>
          )}
          <div className="cards">
            {[
              {
                name: "Backend",
                icon: Server,
                value: status.isSuccess
                  ? "Connected"
                  : status.isError
                    ? "Unavailable"
                    : "Checking",
                detail: "FastAPI · localhost:8000",
              },
              {
                name: "Database",
                icon: Database,
                value:
                  data?.database === "available"
                    ? "Connected"
                    : data?.database === "not_configured"
                      ? "Configuration needed"
                      : data?.database === "unavailable"
                        ? "Unavailable"
                        : "Checking",
                detail: "PostgreSQL · localhost:5432",
              },
              {
                name: "Local AI",
                icon: Sparkles,
                value:
                  data?.ollama === "available"
                    ? "Connected"
                    : status.isError
                      ? "Unknown"
                      : "Checking",
                detail: data?.model ?? "Ollama · localhost:11434",
              },
            ].map((card) => (
              <article className="card" key={card.name}>
                <div className="card-icon">
                  <card.icon size={23} />
                </div>
                <h3>{card.name}</h3>
                <strong
                  className={card.value === "Connected" ? "good" : "pending"}
                >
                  {card.value}
                </strong>
                <p>{card.detail}</p>
              </article>
            ))}
          </div>
          <div className="next">
            <div>
              <span className="eyebrow">NEXT MILESTONE</span>
              <h2>Prepare your academic workspace</h2>
              <p>
                Private PostgreSQL configuration is stored in{" "}
                <code>backend/.env</code>.<br />
                Real-service checks are read-only against the existing quizai
                database.
              </p>
            </div>
            <Database size={58} />
          </div>
          <div className="principles">
            <span>
              <Check size={16} /> Local Ollama generation
            </span>
            <span>
              <Check size={16} /> Teacher-reviewed questions
            </span>
            <span>
              <Check size={16} /> Server-controlled assessment timing
            </span>
          </div>
          <footer>
            QuizAI <span>Education meets artificial intelligence.</span>
            <span>
              Local environment · Full acceptance verification pending
            </span>
          </footer>
        </section>
      </main>
    </div>
  );
}
