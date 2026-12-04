import { useEffect, useState } from "react";
import type { ReactNode } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { api, ApiError, authEpoch, changeAuthEpoch } from "../../api/client";
import { Context } from "./context";
import type { User } from "./context";
export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<unknown>(null);
  const cache = useQueryClient();
  useEffect(() => {
    let active = true;
    const version = authEpoch();
    api<User>("/auth/me")
      .then((u) => {
        if (active && version === authEpoch()) setUser(u);
      })
      .catch((e) => {
        if (active && !(e instanceof ApiError && e.status === 401)) setError(e);
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    const expire = () => {
      changeAuthEpoch();
      setUser(null);
      cache.clear();
    };
    window.addEventListener("quizai-session-expired", expire);
    return () => {
      active = false;
      window.removeEventListener("quizai-session-expired", expire);
    };
  }, [cache]);
  async function signIn(email: string, password: string) {
    changeAuthEpoch();
    const value = await api<User>("/auth/login", "POST", { email, password });
    cache.clear();
    setUser(value);
    setError(null);
    setLoading(false);
  }
  async function signOut() {
    await api("/auth/logout", "POST");
    changeAuthEpoch();
    cache.clear();
    setUser(null);
  }
  async function refreshProfile() {
    setUser(await api<User>("/auth/me"));
  }
  return (
    <Context.Provider
      value={{ user, loading, error, signIn, signOut, refreshProfile }}
    >
      {children}
    </Context.Provider>
  );
}
