import { useState } from "react";
import { Link, Navigate } from "react-router-dom";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { useQuery } from "@tanstack/react-query";
import { GraduationCap, ShieldCheck, Sparkles } from "lucide-react";
import { useAuth } from "../../context/auth";
import { request } from "../../lib/client";
import { ErrorMessage } from "../../components/ui/Feedback";
const schema = z.object({
  email: z.email(),
  password: z.string().min(1).max(128),
  first_name: z.string().optional(),
  last_name: z.string().optional(),
  password_confirmation: z.string().optional(),
  class_id: z.string().optional(),
});
type Values = z.infer<typeof schema>;
export function AuthPage({ registering = false }: { registering?: boolean }) {
  const auth = useAuth(),
    [error, setError] = useState<unknown>(null),
    [registered, setRegistered] = useState(false);
  const form = useForm<Values>({ resolver: zodResolver(schema) });
  const classes = useQuery({
    queryKey: ["registration-classes"],
    queryFn: () =>
      request<
        {
          id: string;
          name: string;
          grade_level: number;
          academic_year_name?: string;
        }[]
      >("/auth/classes"),
    enabled: registering,
  });
  if (auth.user) return <Navigate to="/dashboard" replace />;
  const submit = form.handleSubmit(async (values) => {
    try {
      setError(null);
      if (registering) {
        if (
          values.password.length < 12 ||
          values.password !== values.password_confirmation
        )
          throw new Error("Use at least 12 characters and matching passwords.");
        await request("/auth/register", "POST", values);
        setRegistered(true);
      } else await auth.signIn(values.email, values.password);
    } catch (err) {
      setError(err);
    }
  });
  return (
    <div className="auth-screen">
      <div className="auth-story">
        <Link className="brand" to="/login">
          Quiz<span>AI.</span>
        </Link>
        <div>
          <div className="eyebrow">EDUCATION MEETS ARTIFICIAL INTELLIGENCE</div>
          <h1>
            Less preparation.
            <br />
            <span>More possibility.</span>
          </h1>
          <p>
            Thoughtful assessments, powered by local AI.
            <br />
            Built around your curriculum and your classroom.
          </p>
          <div className="auth-feature">
            <Sparkles /> Generate. Review. Teach.
          </div>
          <div className="auth-feature">
            <ShieldCheck /> Fair timing. Private results.
          </div>
          <div className="auth-feature">
            <GraduationCap /> A clear view of student progress.
          </div>
        </div>
        <span>QuizAI · Your classroom, thoughtfully connected.</span>
      </div>
      <div className="auth-panel">
        <div className="auth-form">
          <Link className="brand dark-brand" to="/login">
            Quiz<span>AI.</span>
          </Link>
          <h2>
            {registered
              ? "You’re registered"
              : registering
                ? "Join your classroom"
                : "Welcome back"}
          </h2>
          <p className="muted">
            {registered
              ? "Your enrollment is pending teacher approval."
              : registering
                ? "Create your student account to get started."
                : "Sign in to your QuizAI account."}
          </p>
          <ErrorMessage error={error || auth.error || classes.error} />
          {registered ? (
            <Link className="primary" to="/login">
              Sign in
            </Link>
          ) : (
            <form onSubmit={submit}>
              {registering && (
                <div className="form-grid">
                  <label>
                    First name
                    <input required {...form.register("first_name")} />
                  </label>
                  <label>
                    Last name
                    <input required {...form.register("last_name")} />
                  </label>
                </div>
              )}
              <label>
                {registering ? "Gmail address" : "Email"}
                <input
                  type="email"
                  autoComplete="email"
                  required
                  {...form.register("email")}
                />
              </label>
              {form.formState.errors.email && (
                <p role="alert">Enter a valid email address.</p>
              )}
              <label>
                Password
                <input
                  type="password"
                  autoComplete={
                    registering ? "new-password" : "current-password"
                  }
                  minLength={registering ? 12 : 1}
                  required
                  {...form.register("password")}
                />
              </label>
              {registering && (
                <>
                  <label>
                    Confirm password
                    <input
                      type="password"
                      autoComplete="new-password"
                      required
                      {...form.register("password_confirmation")}
                    />
                  </label>
                  <label>
                    Class
                    <select required {...form.register("class_id")}>
                      <option value="">Select your class</option>
                      {classes.data?.map((c) => (
                        <option key={c.id} value={c.id}>
                          {c.name} · Grade {c.grade_level}
                          {c.academic_year_name
                            ? ` · ${c.academic_year_name}`
                            : ""}
                        </option>
                      ))}
                    </select>
                  </label>
                  {classes.data?.length === 0 && (
                    <p className="muted">
                      No classes are configured yet. Ask your teacher to
                      complete academic setup.
                    </p>
                  )}
                  <p className="muted">
                    A Gmail address is required. Email ownership is not
                    verified.
                  </p>
                </>
              )}
              <button
                className="primary full"
                disabled={
                  form.formState.isSubmitting ||
                  auth.loading ||
                  (registering && !classes.data?.length)
                }
              >
                {form.formState.isSubmitting
                  ? "Please wait…"
                  : registering
                    ? "Create student account"
                    : "Sign in"}
              </button>
            </form>
          )}
          <p className="auth-link">
            {registering ? "Already have an account?" : "New to QuizAI?"}{" "}
            <Link to={registering ? "/login" : "/register"}>
              {registering ? "Sign in" : "Register as a student"}
            </Link>
          </p>
        </div>
      </div>
    </div>
  );
}
