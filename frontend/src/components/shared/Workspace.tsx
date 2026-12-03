import { NavLink, Navigate, Outlet } from "react-router-dom";
import {
  BookOpen,
  ClipboardList,
  GraduationCap,
  LayoutDashboard,
  LogOut,
  Settings,
  Trophy,
  Users,
} from "lucide-react";
import { useState } from "react";
import { useAuth } from "../../context/auth";
import { ErrorMessage, Loading } from "../ui/Feedback";
export function Workspace() {
  const { user, loading, signOut } = useAuth();
  const [error, setError] = useState<unknown>(null);
  if (loading) return <Loading />;
  if (!user) return <Navigate to="/login" replace />;
  const links =
    user.role === "teacher"
      ? ([
          ["/dashboard", "Dashboard", LayoutDashboard],
          ["/quizzes/new", "Create quiz", ClipboardList],
          ["/curriculum", "Curriculum", BookOpen],
          ["/academics", "Classes & students", Users],
          ["/results", "Results", Trophy],
        ] as const)
      : ([
          ["/dashboard", "My assessments", LayoutDashboard],
          ["/results", "Academic history", Trophy],
        ] as const);
  return (
    <div className="shell">
      <aside>
        <NavLink className="brand" to="/dashboard">
          Quiz<span>AI.</span>
        </NavLink>
        <div className="workspace">ACADEMIC WORKSPACE</div>
        {links.map(([path, name, Icon]) => (
          <NavLink
            key={path}
            to={path}
            className={({ isActive }) => `nav ${isActive ? "active" : ""}`}
          >
            <Icon size={18} />
            {name}
          </NavLink>
        ))}
        <NavLink className="nav" to="/profile">
          <Settings size={18} />
          My profile
        </NavLink>
        <NavLink className="nav" to="/system">
          <Settings size={18} />
          Environment
        </NavLink>
        <div className="sidebar-bottom">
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
