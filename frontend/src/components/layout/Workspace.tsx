import { useEffect, useState } from "react";
import { NavLink, Navigate, Outlet } from "react-router-dom";
import {
  LayoutDashboard,
  School,
  Users,
  BookOpen,
  ClipboardList,
  Table,
  Settings,
  UserRound,
  GraduationCap,
  Menu,
  LogOut,
} from "lucide-react";
import { useAuth } from "../../features/auth/context";
import { Loading, Button, ErrorState } from "../ui";
const teacher = [
  ["Dashboard", "/dashboard", LayoutDashboard],
  ["Classrooms", "/classrooms", School],
  ["Students", "/students", Users],
  ["Subjects", "/subjects", BookOpen],
  ["Quizzes", "/quizzes", ClipboardList],
  ["Gradebook", "/gradebook", Table],
  ["Settings", "/settings", Settings],
] as const;
const student = [
  ["Dashboard", "/dashboard", LayoutDashboard],
  ["My Subjects", "/subjects", BookOpen],
  ["My Quizzes", "/quizzes", ClipboardList],
  ["My Grades", "/grades", GraduationCap],
  ["My Profile", "/profile", UserRound],
] as const;
export function Workspace() {
  const auth = useAuth();
  const [open, setOpen] = useState(false);
  const [error, setError] = useState<unknown>(null);
  useEffect(() => {
    const close = (event: KeyboardEvent) => {
      if (event.key === "Escape") setOpen(false);
    };
    window.addEventListener("keydown", close);
    return () => window.removeEventListener("keydown", close);
  }, []);
  if (auth.loading) return <Loading />;
  if (!auth.user) return <Navigate to="/login" replace />;
  return (
    <>
      <a className="skip" href="#main-content">
        Skip to content
      </a>
      <aside
        id="workspace-navigation"
        className={`sidebar ${open ? "open" : ""}`}
        aria-label="Workspace navigation"
      >
        <div className="actions between">
          <LinkBrand />
          <Button
            className="mobile-menu"
            aria-label="Close navigation"
            onClick={() => setOpen(false)}
          >
            ×
          </Button>
        </div>
        <nav>
          {(auth.user.role === "teacher" ? teacher : student).map(
            ([label, path, Icon]) => (
              <NavLink key={path} to={path} onClick={() => setOpen(false)}>
                <Icon size={18} />
                {label}
              </NavLink>
            ),
          )}
        </nav>
        <footer>
          <span>
            {auth.user.first_name} {auth.user.last_name}
            <br />
            {auth.user.role}
          </span>
          <Button onClick={() => auth.signOut().catch(setError)}>
            <LogOut size={16} />
            Sign out
          </Button>
        </footer>
      </aside>
      {open && (
        <button
          className="menu-backdrop"
          aria-label="Close navigation backdrop"
          onClick={() => setOpen(false)}
        />
      )}
      <div className="workspace">
        <header className="topbar">
          <Button
            className="mobile-menu"
            aria-expanded={open}
            aria-controls="workspace-navigation"
            onClick={() => setOpen(!open)}
          >
            <Menu size={18} />
            {open ? "Close menu" : "Menu"}
          </Button>
          <span>
            {auth.user.role === "teacher"
              ? "Teacher workspace"
              : "Student workspace"}
          </span>
          <span>QuizAI V2</span>
        </header>
        <main id="main-content">
          <ErrorState error={error} />
          <Outlet />
        </main>
      </div>
    </>
  );
}
function LinkBrand() {
  return (
    <NavLink className="brand" to="/dashboard">
      Quiz<span>AI.</span>
    </NavLink>
  );
}
