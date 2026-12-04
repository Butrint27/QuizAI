import { NavLink, Navigate, Outlet } from "react-router-dom";
import {
  BookOpen,
  ClipboardList,
  GraduationCap,
  LayoutDashboard,
  LogOut,
  Menu,
  X,
  Settings,
  Trophy,
  Users,
} from "lucide-react";
import { useRef, useState } from "react";
import { useAuth } from "../../context/auth";
import { ErrorMessage, Loading } from "../ui/Feedback";
export function Workspace() {
  const { user, loading, signOut } = useAuth();
  const [error, setError] = useState<unknown>(null);
  const [navigationOpen, setNavigationOpen] = useState(false);
  const navigationToggle = useRef<HTMLButtonElement>(null);
  if (loading) return <Loading />;
  if (!user) return <Navigate to="/login" replace />;
  const links =
    user.role === "teacher"
      ? ([
          ["/dashboard", "Dashboard", LayoutDashboard],
          ["/quizzes/new", "Create quiz", ClipboardList],
          ["/curriculum", "Curriculum", BookOpen],
          ["/academics", "Academic management", Users],
          ["/quizzes", "My quizzes", ClipboardList],
          ["/assessments/live", "Live assessments", ClipboardList],
          ["/results", "Results", Trophy],
        ] as const)
      : ([
          ["/dashboard", "My assessments", LayoutDashboard],
          ["/results", "Academic history", Trophy],
        ] as const);
  return (
    <div className="shell">
      <aside
        onKeyDown={(event) => {
          if (event.key === "Escape" && navigationOpen) {
            setNavigationOpen(false);
            navigationToggle.current?.focus();
          }
        }}
      >
        <NavLink
          className="brand"
          to="/dashboard"
          onClick={() => setNavigationOpen(false)}
        >
          Quiz<span>AI.</span>
        </NavLink>
        <button
          ref={navigationToggle}
          className="nav-toggle"
          type="button"
          aria-controls="workspace-navigation"
          aria-expanded={navigationOpen}
          aria-label={navigationOpen ? "Close navigation" : "Open navigation"}
          onClick={() => setNavigationOpen(!navigationOpen)}
        >
          {navigationOpen ? <X size={20} /> : <Menu size={20} />}
          Menu
        </button>
        <div className="workspace">ACADEMIC WORKSPACE</div>
        <nav
          id="workspace-navigation"
          aria-label="Main navigation"
          className={`workspace-nav${navigationOpen ? " is-open" : ""}`}
        >
          {links.map(([path, name, Icon]) => (
            <NavLink
              key={path}
              to={path}
              end={path === "/quizzes"}
              onClick={() => setNavigationOpen(false)}
              className={({ isActive }) => `nav ${isActive ? "active" : ""}`}
            >
              <Icon size={18} />
              {name}
            </NavLink>
          ))}
        </nav>
        <div className="sidebar-bottom">
          <NavLink
            className={({ isActive }) => `nav ${isActive ? "active" : ""}`}
            to="/profile"
            onClick={() => setNavigationOpen(false)}
          >
            <Settings size={18} />
            My profile
          </NavLink>
          <GraduationCap />
          <p>
            {user.first_name} {user.last_name}
            <br />
            {user.role === "teacher" ? "Teacher" : "Student"}
          </p>
          <button onClick={() => signOut().catch(setError)}>
            <LogOut size={16} />
            Sign out
          </button>
        </div>
      </aside>
      <main>
        <header>
          <span>
            QuizAI /{" "}
            <b>
              {user.role === "teacher"
                ? "Teacher workspace"
                : "Student workspace"}
            </b>
          </span>
          <span>School time · Europe/Belgrade</span>
        </header>
        <section className="app-page">
          <ErrorMessage error={error} />
          <Outlet />
        </section>
      </main>
    </div>
  );
}
