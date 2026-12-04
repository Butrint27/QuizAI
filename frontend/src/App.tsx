import { ProfilePage } from "./features/auth/ProfilePage";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { lazy, Suspense } from "react";
import type { ReactNode } from "react";
import { AuthProvider } from "./context/AuthContext";
import { useAuth } from "./context/auth";
import { Workspace } from "./components/shared/Workspace";
import { AuthPage } from "./features/auth/AuthPage";
import { DashboardPage } from "./features/dashboard/DashboardPage";
import { AcademicsPage } from "./features/academics/AcademicsPage";
import { CurriculumPage } from "./features/curriculum/CurriculumPage";
import { QuizListPage } from "./features/quizzes/QuizListPage";
import { CreateQuizPage } from "./features/quizzes/CreateQuizPage";
import { ReviewQuizPage } from "./features/quizzes/ReviewQuizPage";
import { AttemptPage } from "./features/attempts/AttemptPage";
const ResultsPage = lazy(() =>
  import("./features/results/ResultsPage").then((m) => ({
    default: m.ResultsPage,
  })),
);
const client = new QueryClient({
  defaultOptions: { queries: { retry: 1, refetchOnWindowFocus: true } },
});
function TeacherOnly({ children }: { children: ReactNode }) {
  const { user } = useAuth();
  return user?.role === "teacher" ? (
    children
  ) : (
    <Navigate to="/dashboard" replace />
  );
}
export default function App() {
  return (
    <QueryClientProvider client={client}>
      <BrowserRouter>
        <AuthProvider>
          <Suspense fallback={<p role="status">Loading page…</p>}>
            <Routes>
              <Route path="/login" element={<AuthPage />} />
              <Route path="/register" element={<AuthPage registering />} />
              <Route element={<Workspace />}>
                <Route path="/dashboard" element={<DashboardPage />} />
                <Route
                  path="/academics/:section?"
                  element={
                    <TeacherOnly>
                      <AcademicsPage />
                    </TeacherOnly>
                  }
                />
                <Route
                  path="/curriculum"
                  element={
                    <TeacherOnly>
                      <CurriculumPage />
                    </TeacherOnly>
                  }
                />
                <Route
                  path="/quizzes"
                  element={
                    <TeacherOnly>
                      <QuizListPage />
                    </TeacherOnly>
                  }
                />
                <Route
                  path="/assessments/live"
                  element={
                    <TeacherOnly>
                      <QuizListPage live />
                    </TeacherOnly>
                  }
                />
                <Route
                  path="/quizzes/new"
                  element={
                    <TeacherOnly>
                      <CreateQuizPage />
                    </TeacherOnly>
                  }
                />
                <Route
                  path="/quizzes/:id"
                  element={
                    <TeacherOnly>
                      <ReviewQuizPage />
                    </TeacherOnly>
                  }
                />
                <Route path="/attempts/:id" element={<AttemptPage />} />
                <Route path="/profile" element={<ProfilePage />} />
                <Route path="/results" element={<ResultsPage />} />
              </Route>
              <Route path="*" element={<Navigate to="/dashboard" replace />} />
            </Routes>
          </Suspense>
        </AuthProvider>
      </BrowserRouter>
    </QueryClientProvider>
  );
}
