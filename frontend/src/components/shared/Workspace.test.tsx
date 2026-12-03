import { expect, it, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { Workspace } from "./Workspace";
vi.mock("../../context/auth", () => ({
  useAuth: () => ({ user: null, loading: false }),
}));
it("redirects unauthenticated visitors to sign in", () => {
  render(
    <MemoryRouter initialEntries={["/dashboard"]}>
      <Routes>
        <Route path="/dashboard" element={<Workspace />} />
        <Route path="/login" element={<p>Sign in required</p>} />
      </Routes>
    </MemoryRouter>,
  );
  expect(screen.getByText("Sign in required")).toBeTruthy();
});
