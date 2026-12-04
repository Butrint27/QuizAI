import { Component, lazy, Suspense } from "react";
import type { ReactNode } from "react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { AuthProvider } from "../features/auth/AuthProvider";
import { useAuth } from "../features/auth/context";
import { AuthPage } from "../features/auth/AuthPage";
import { ConnectionNotice } from "../components/layout/ConnectionNotice";
import { Workspace } from "../components/layout/Workspace";
import { ProfilePage } from "../features/profile/ProfilePage";
import { Button, Loading } from "../components/ui";
import { Link } from "react-router-dom";
import { Dashboard, StudentSubjects } from "../features/dashboard/Dashboard";
const ClassroomsPage = lazy(() =>
  import("../features/academics/ClassroomsPage").then((m) => ({
    default: m.ClassroomsPage,
  })),
);
const ClassroomDetail = lazy(() =>
  import("../features/academics/ClassroomDetail").then((m) => ({
    default: m.ClassroomDetail,
  })),
);
const StudentsPage = lazy(() =>
  import("../features/academics/StudentsPage").then((m) => ({
    default: m.StudentsPage,
  })),
);
const SubjectsPage = lazy(() =>
  import("../features/academics/SubjectsPage").then((m) => ({
    default: m.SubjectsPage,
  })),
);
const CurriculumPage = lazy(() =>
  import("../features/curriculum/CurriculumPage").then((m) => ({
    default: m.CurriculumPage,
  })),
);
const CreateAssessment = lazy(() =>
  import("../features/assessments/CreateAssessment").then((m) => ({
    default: m.CreateAssessment,
  })),
);
const ReviewAssessment = lazy(() =>
  import("../features/assessments/ReviewAssessment").then((m) => ({
    default: m.ReviewAssessment,
  })),
);
const QuizListPage = lazy(() =>
  import("../features/assessments/QuizListPage").then((m) => ({
    default: m.QuizListPage,
  })),
);
import { StudentSessions } from "../features/assessments/StudentSessions";
const AttemptPage = lazy(() =>
  import("../features/attempts/AttemptPage").then((m) => ({
    default: m.AttemptPage,
  })),
);
const ResultPage = lazy(() =>
  import("../features/grading/ResultPage").then((m) => ({
    default: m.ResultPage,
  })),
);
const GradebookPage = lazy(() =>
  import("../features/grading/GradebookPage").then((m) => ({
    default: m.GradebookPage,
  })),
);
const GradingPolicies = lazy(() =>
  import("../features/grading/GradingPolicies").then((m) => ({
    default: m.GradingPolicies,
  })),
);
const SessionPage = lazy(() =>
  import("../features/assessments/SessionPage").then((m) => ({
    default: m.SessionPage,
  })),
);
const AcademicSettings = lazy(() =>
  import("../features/academics/AcademicSettings").then((m) => ({
    default: m.AcademicSettings,
  })),
);
import { StudentMemberships } from "../features/academics/StudentMemberships";
const client = new QueryClient({
  defaultOptions: { queries: { retry: 1, refetchOnWindowFocus: true } },
});
class ErrorBoundary extends Component<
  { children: ReactNode },
  { failed: boolean }
> {
  state = { failed: false };
  static getDerivedStateFromError() {
    return { failed: true };
  }
  render() {
    return this.state.failed ? (
      <main>
        <h1>The page could not be displayed</h1>
        <p>Your saved data is still on the server.</p>
        <button onClick={() => window.location.reload()}>Reload QuizAI</button>
      </main>
    ) : (
      this.props.children
    );
  }
}
function TeacherOnly({ children }: { children: ReactNode }) {
  const { user } = useAuth();
  return user?.role === "teacher" ? (
    children
  ) : (
    <Navigate to="/dashboard" replace />
  );
}
function Quizzes() {
  const { user } = useAuth();
  return user?.role === "teacher" ? <QuizListPage /> : <StudentSessions />;
}
function Subjects() {
  const { user } = useAuth();
  return user?.role === "teacher" ? <SubjectsPage /> : <StudentSubjects />;
}
function Settings() {
  const { user } = useAuth();
  return (
    <>
      {user?.role === "teacher" && (
        <p>
          <Link to="/settings/academics">
            <Button>Academic configuration</Button>
          </Link>{" "}
          <Link to="/settings/grading">
            <Button>Grading policies</Button>
          </Link>
        </p>
      )}
      <ProfilePage />
      {user?.role === "student" && <StudentMemberships />}
    </>
  );
}
export default function App() {
  return (
    <ErrorBoundary>
      <QueryClientProvider client={client}>
        <BrowserRouter>
          <AuthProvider>
            <ConnectionNotice />
            <Suspense fallback={<Loading />}>
              <Routes>
                <Route path="/login" element={<AuthPage />} />
                <Route
                  path="/register/teacher"
                  element={<AuthPage registration="teacher" />}
                />
                <Route
                  path="/register/student"
                  element={<AuthPage registration="student" />}
                />
                <Route element={<Workspace />}>
                  <Route path="/dashboard" element={<Dashboard />} />
                  <Route path="/profile" element={<Settings />} />
                  <Route path="/settings" element={<Settings />} />
                  <Route
                    path="/settings/academics"
                    element={
                      <TeacherOnly>
                        <AcademicSettings />
                      </TeacherOnly>
                    }
                  />
                  <Route
                    path="/classrooms"
                    element={
                      <TeacherOnly>
                        <ClassroomsPage />
                      </TeacherOnly>
                    }
                  />
                  <Route
                    path="/classrooms/:id"
                    element={
                      <TeacherOnly>
                        <ClassroomDetail />
                      </TeacherOnly>
                    }
                  />
                  <Route
                    path="/students"
                    element={
                      <TeacherOnly>
                        <StudentsPage />
                      </TeacherOnly>
                    }
                  />
                  <Route path="/quizzes" element={<Quizzes />} />
                  <Route
                    path="/quizzes/new"
                    element={
                      <TeacherOnly>
                        <CreateAssessment />
                      </TeacherOnly>
                    }
                  />
                  <Route
                    path="/quizzes/:id"
                    element={
                      <TeacherOnly>
                        <ReviewAssessment />
                      </TeacherOnly>
                    }
                  />
                  <Route
                    path="/sessions/:id"
                    element={
                      <TeacherOnly>
                        <SessionPage />
                      </TeacherOnly>
                    }
                  />
                  <Route
                    path="/gradebook"
                    element={
                      <TeacherOnly>
                        <GradebookPage />
                      </TeacherOnly>
                    }
                  />
                  <Route path="/grades" element={<GradebookPage />} />
                  <Route
                    path="/settings/grading"
                    element={
                      <TeacherOnly>
                        <GradingPolicies />
                      </TeacherOnly>
                    }
                  />
                  <Route path="/attempts/:id" element={<AttemptPage />} />
                  <Route
                    path="/attempts/:id/results"
                    element={<ResultPage />}
                  />
                  <Route path="/subjects" element={<Subjects />} />
                  <Route
                    path="/subjects/:id/curriculum"
                    element={
                      <TeacherOnly>
                        <CurriculumPage />
                      </TeacherOnly>
                    }
                  />
                </Route>
                <Route
                  path="*"
                  element={<Navigate to="/dashboard" replace />}
                />
              </Routes>
            </Suspense>
          </AuthProvider>
        </BrowserRouter>
      </QueryClientProvider>
    </ErrorBoundary>
  );
}
