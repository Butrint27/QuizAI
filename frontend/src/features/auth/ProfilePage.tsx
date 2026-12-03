import { useState } from "react";
import { useMutation } from "@tanstack/react-query";
import { useNavigate } from "react-router-dom";
import { useAuth } from "../../context/auth";
import { ErrorMessage, PageTitle } from "../../components/ui/Feedback";
import { request } from "../../lib/client";
export function ProfilePage() {
  const { user } = useAuth(),
    navigate = useNavigate(),
    [saved, setSaved] = useState("");
  const update = useMutation({
    mutationFn: (body: unknown) => request("/auth/me", "PATCH", body),
    onSuccess: () =>
      setSaved("Profile saved. Reload to update your name in navigation."),
  });
  const password = useMutation({
    mutationFn: (body: unknown) =>
      request("/auth/change-password", "POST", body),
    onSuccess: () => {
      window.dispatchEvent(new Event("quizai-session-expired"));
      navigate("/login");
    },
  });
  return (
    <>
      <PageTitle
        title="My profile"
        description="Manage your name and protect your account."
      />
      <ErrorMessage error={update.error || password.error} />
      {saved && (
        <p role="status" className="notice">
          {saved}
        </p>
      )}
      <form
        className="panel"
        onSubmit={(e) => {
          e.preventDefault();
          const f = new FormData(e.currentTarget);
          update.mutate({
            first_name: f.get("first"),
            last_name: f.get("last"),
          });
        }}
      >
        <h2>Profile information</h2>
        <p className="muted">
          {user?.email} · {user?.role}
        </p>
        <div className="form-grid">
          <label>
            First name
            <input
              name="first"
              defaultValue={user?.first_name}
              required
              maxLength={100}
            />
          </label>
          <label>
            Last name
            <input
              name="last"
              defaultValue={user?.last_name}
              required
              maxLength={100}
            />
          </label>
        </div>
        <button className="primary" disabled={update.isPending}>
          Save profile
        </button>
      </form>
      <form
        className="panel"
        onSubmit={(e) => {
          e.preventDefault();
          const f = new FormData(e.currentTarget);
          password.mutate({
            current_password: f.get("current"),
            new_password: f.get("new"),
            password_confirmation: f.get("confirm"),
          });
        }}
      >
        <h2>Change password</h2>
        <p className="muted">
          Changing your password signs out all existing sessions. Sign in again
          to resume saved work.
        </p>
        <label>
          Current password
          <input
            name="current"
            type="password"
            autoComplete="current-password"
            required
            maxLength={128}
          />
        </label>
        <div className="form-grid">
          <label>
            New password
            <input
              name="new"
              type="password"
              autoComplete="new-password"
              required
              minLength={12}
              maxLength={128}
            />
          </label>
          <label>
            Confirm password
            <input
              name="confirm"
              type="password"
              autoComplete="new-password"
              required
              minLength={12}
              maxLength={128}
            />
          </label>
        </div>
        <button className="primary" disabled={password.isPending}>
          Change password
        </button>
      </form>
    </>
  );
}
