import { useState } from "react";
import { useMutation } from "@tanstack/react-query";
import { api } from "../../api/client";
import { useAuth } from "../auth/context";
import {
  Button,
  Input,
  Card,
  PageHeader,
  ErrorState,
  Dialog,
} from "../../components/ui";
export function ProfilePage() {
  const auth = useAuth();
  const [confirm, setConfirm] = useState(false);
  const [notice, setNotice] = useState("");
  const save = useMutation({
    mutationFn: (body: unknown) => api("/auth/me", "PATCH", body),
    onSuccess: async () => {
      await auth.refreshProfile();
      setNotice("Profile saved.");
    },
  });
  const password = useMutation({
    mutationFn: (body: unknown) => api("/auth/password", "POST", body),
    onSuccess: () => window.location.assign("/login"),
  });
  const deactivate = useMutation({
    mutationFn: (body: unknown) => api("/auth/deactivate", "POST", body),
    onSuccess: () => window.location.assign("/login"),
  });
  return (
    <>
      <PageHeader
        title="My profile"
        description="Personal information and account security"
      />
      <ErrorState error={save.error || password.error || deactivate.error} />
      {notice && (
        <p role="status" className="notice">
          {notice}
        </p>
      )}
      <div className="stack">
        <Card>
          <h2>Personal information</h2>
          <form
            className="stack"
            onSubmit={(e) => {
              e.preventDefault();
              const f = new FormData(e.currentTarget);
              save.mutate({
                first_name: f.get("first_name"),
                last_name: f.get("last_name"),
              });
            }}
          >
            <div className="fields">
              <Input
                label="First name"
                name="first_name"
                required
                defaultValue={auth.user?.first_name}
              />
              <Input
                label="Last name"
                name="last_name"
                required
                defaultValue={auth.user?.last_name}
              />
            </div>
            <p>
              {auth.user?.email} · {auth.user?.role}
            </p>
            <div>
              <Button variant="primary" disabled={save.isPending}>
                Save profile
              </Button>
            </div>
          </form>
        </Card>
        <Card>
          <h2>Change password</h2>
          <p className="muted">
            Changing your password signs out all your sessions.
          </p>
          <form
            className="stack"
            onSubmit={(e) => {
              e.preventDefault();
              const f = new FormData(e.currentTarget);
              password.mutate(Object.fromEntries(f));
            }}
          >
            <Input
              label="Current password"
              name="current_password"
              type="password"
              required
              autoComplete="current-password"
            />
            <div className="fields">
              <Input
                label="New password"
                name="new_password"
                type="password"
                minLength={12}
                required
                autoComplete="new-password"
              />
              <Input
                label="Confirm new password"
                name="password_confirmation"
                type="password"
                required
                autoComplete="new-password"
              />
            </div>
            <div>
              <Button disabled={password.isPending}>Change password</Button>
            </div>
          </form>
        </Card>
        <Card>
          <h2>Deactivate account</h2>
          <p>
            Academic records remain preserved. You will lose sign-in access.
          </p>
          <Button variant="danger" onClick={() => setConfirm(true)}>
            Deactivate my account
          </Button>
        </Card>
      </div>
      {confirm && (
        <Dialog
          title="Deactivate your account?"
          onClose={() => setConfirm(false)}
        >
          <form
            className="stack"
            onSubmit={(e) => {
              e.preventDefault();
              deactivate.mutate({
                password: new FormData(e.currentTarget).get("password"),
              });
            }}
          >
            <Input
              label="Confirm your password"
              type="password"
              name="password"
              required
            />
            <ErrorState error={deactivate.error} />
            <Button variant="danger" disabled={deactivate.isPending}>
              Confirm deactivation
            </Button>
          </form>
        </Dialog>
      )}
    </>
  );
}
