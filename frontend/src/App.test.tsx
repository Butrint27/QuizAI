import type { ReactNode } from "react";
import { afterEach, expect, it, vi } from "vitest";
import { cleanup, render, screen } from "@testing-library/react";
import App from "./App";
vi.mock("./context/AuthContext", () => ({
  AuthProvider: ({ children }: { children: ReactNode }) => children,
}));
vi.mock("./context/auth", () => ({
  useAuth: () => ({ user: { role: "teacher" }, loading: false }),
}));
vi.mock("./components/shared/Workspace", async () => {
  const { Outlet } = await import("react-router-dom");
  return { Workspace: () => <Outlet /> };
});
vi.mock("./features/auth/AuthPage", () => ({
  AuthPage: ({ registering }: { registering?: boolean }) => (
    <p>{registering ? "registration" : "login"}</p>
  ),
}));
vi.mock("./features/auth/ProfilePage", () => ({
  ProfilePage: () => <p>profile</p>,
}));
vi.mock("./features/dashboard/DashboardPage", () => ({
  DashboardPage: () => <p>dashboard</p>,
}));
vi.mock("./features/academics/AcademicsPage", () => ({
  AcademicsPage: () => <p>academics</p>,
}));
vi.mock("./features/curriculum/CurriculumPage", () => ({
  CurriculumPage: () => <p>curriculum</p>,
}));
vi.mock("./features/quizzes/CreateQuizPage", () => ({
  CreateQuizPage: () => <p>create quiz</p>,
}));
vi.mock("./features/quizzes/ReviewQuizPage", () => ({
  ReviewQuizPage: () => <p>review quiz</p>,
}));
vi.mock("./features/attempts/AttemptPage", () => ({
  AttemptPage: () => <p>attempt</p>,
}));
vi.mock("./features/results/ResultsPage", () => ({
  ResultsPage: () => <p>results</p>,
}));
vi.mock("./features/quizzes/QuizListPage", () => ({
  QuizListPage: ({ live }: { live?: boolean }) => (
    <p>{live ? "live assessments" : "my quizzes"}</p>
  ),
}));
afterEach(cleanup);
it.each([
  ["/login", "login"],
  ["/register", "registration"],
  ["/dashboard", "dashboard"],
  ["/academics", "academics"],
  ["/academics/years", "academics"],
  ["/academics/semesters", "academics"],
  ["/academics/classes", "academics"],
  ["/academics/subjects", "academics"],
  ["/academics/assignments", "academics"],
  ["/academics/students", "academics"],
  ["/quizzes", "my quizzes"],
  ["/assessments/live", "live assessments"],
  ["/curriculum", "curriculum"],
  ["/quizzes/new", "create quiz"],
  ["/quizzes/test-quiz", "review quiz"],
  ["/attempts/test-attempt", "attempt"],
  ["/profile", "profile"],
  ["/results", "results"],
  ["/system", "dashboard"],
  ["/unknown", "dashboard"],
])("routes %s to the expected remaining page", async (path, expected) => {
  window.history.replaceState({}, "", path);
  render(<App />);
  expect(await screen.findByText(expected)).toBeTruthy();
});
