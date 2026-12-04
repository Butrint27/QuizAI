import { useState } from "react";
import { Link, Navigate } from "react-router-dom";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { useQuery } from "@tanstack/react-query";
import { GraduationCap } from "lucide-react";
import { api } from "../../api/client";
import { Button, Input, Select, ErrorState } from "../../components/ui";
import { useAuth } from "./context";
const schema = z.object({
  email: z.email(),
  password: z.string().min(1),
  first_name: z.string().optional(),
  last_name: z.string().optional(),
  password_confirmation: z.string().optional(),
  school_access_code: z.string().optional(),
  classroom_id: z.string().optional(),
});
type Values = z.infer<typeof schema>;
type Classroom = {
  id: string;
  name: string;
  grade_level: number;
  academic_year: string;
};
export function AuthPage({
  registration,
}: {
  registration?: "teacher" | "student";
}) {
  const auth = useAuth();
  const [error, setError] = useState<unknown>(null);
  const [registered, setRegistered] = useState(false);
  const form = useForm<Values>({ resolver: zodResolver(schema) });
  const classes = useQuery({
    queryKey: ["public-classrooms"],
    queryFn: () => api<Classroom[]>("/auth/classrooms"),
    enabled: registration === "student",
  });
  if (auth.user) return <Navigate to="/dashboard" replace />;
  const submit = form.handleSubmit(async (data) => {
    setError(null);
    try {
      if (registration) {
        if (
          (data.first_name ?? "").trim() === "" ||
          (data.last_name ?? "").trim() === ""
        )
          throw new Error("Enter your first and last name.");
        if (
          data.password.length < 12 ||
          data.password !== data.password_confirmation
        )
          throw new Error(
            "Use matching passwords with at least 12 characters.",
          );
        const body = {
          first_name: data.first_name,
          last_name: data.last_name,
          email: data.email,
          password: data.password,
          password_confirmation: data.password_confirmation,
          ...(registration === "teacher"
            ? { school_access_code: data.school_access_code }
            : { classroom_id: data.classroom_id }),
        };
        await api(`/auth/register/${registration}`, "POST", body);
        setRegistered(true);
      } else await auth.signIn(data.email, data.password);
    } catch (e) {
      setError(e);
    }
  });
  return (
    <div className="auth">
      <aside className="auth-story">
        <Link className="brand" to="/login">
          Quiz<span>AI.</span>
        </Link>
        <div className="pitch">
          <GraduationCap size={40} />
          <h1>
            Thoughtful assessments.
            <br />
            Meaningful progress.
          </h1>
          <p>
            Local AI, teacher-reviewed questions and clear feedback for every
            student.
          </p>
        </div>
        <small>QuizAI V2 · Educational portfolio</small>
      </aside>
      <div className="auth-form">
        <h1>
          {registration ? `Create ${registration} account` : "Welcome back"}
        </h1>
        <p className="muted">
          {registration === "teacher"
            ? "Use your school access code to join as a teacher."
            : registration === "student"
              ? "Choose your classroom. Its owner will review your enrollment."
              : "Sign in to your classroom workspace."}
        </p>
        <ErrorState error={error || auth.error} />
        {registered ? (
          <div className="notice" role="status">
            <p>
              {registration === "student"
                ? "Account created. Your classroom enrollment is pending approval."
                : "Teacher account created."}
            </p>
            <Link to="/login">Sign in</Link>
          </div>
        ) : (
          <form onSubmit={submit}>
            {registration && (
              <div className="fields">
                <Input
                  label="First name"
                  required
                  {...form.register("first_name")}
                />
                <Input
                  label="Last name"
                  required
                  {...form.register("last_name")}
                />
              </div>
            )}
            <Input
              label="Email"
              type="email"
              autoComplete="email"
              error={form.formState.errors.email?.message}
              {...form.register("email")}
            />
            <Input
              label="Password"
              type="password"
              autoComplete={registration ? "new-password" : "current-password"}
              error={form.formState.errors.password?.message}
              {...form.register("password")}
            />
            {registration && (
              <>
                <small>
                  Use at least 12 characters. Never share your password.
                </small>
                <Input
                  label="Confirm password"
                  type="password"
                  required
                  autoComplete="new-password"
                  {...form.register("password_confirmation")}
                />
              </>
            )}
            {registration === "teacher" && (
              <Input
                label="School access code"
                type="password"
                required
                autoComplete="off"
                {...form.register("school_access_code")}
              />
            )}
            {registration === "student" && (
              <>
                <ErrorState
                  error={classes.error}
                  retry={() => classes.refetch()}
                />
                <Select
                  label="Classroom"
                  required
                  disabled={
                    classes.isLoading ||
                    classes.isError ||
                    !classes.data?.length
                  }
                  {...form.register("classroom_id")}
                >
                  <option value="">Choose your classroom</option>
                  {classes.data?.map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.name} · Grade {c.grade_level} · {c.academic_year}
                    </option>
                  ))}
                </Select>
                {classes.data?.length === 0 && (
                  <p className="notice">
                    No classrooms are available yet. Ask your teacher to create
                    one.
                  </p>
                )}
              </>
            )}
            <Button
              variant="primary"
              disabled={
                form.formState.isSubmitting ||
                auth.loading ||
                (registration === "student" && !classes.data?.length)
              }
            >
              {form.formState.isSubmitting
                ? "Saving…"
                : registration
                  ? "Create account"
                  : "Sign in"}
            </Button>
          </form>
        )}
        <p>
          {registration ? (
            <Link to="/login">Already registered? Sign in</Link>
          ) : (
            <>
              New here? <Link to="/register/student">Join as a student</Link> ·{" "}
              <Link to="/register/teacher">Join as a teacher</Link>
            </>
          )}
        </p>
      </div>
    </div>
  );
}
