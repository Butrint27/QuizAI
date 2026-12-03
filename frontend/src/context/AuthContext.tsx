import { useEffect, useState } from "react";
import type { ReactNode } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { Context } from "./auth";
import type { User } from "./auth";
import { ApiError, request } from "../lib/client";
export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null),
    [loading, setLoading] = useState(true),
    [error, setError] = useState("");
  const cache = useQueryClient();
  useEffect(() => {
    let active = true;
    request<User>("/auth/me")
      .then((value) => {
        if (active) setUser(value);
      })
      .catch((err) => {
        if (active && (!(err instanceof ApiError) || err.status !== 401))
          setError(err.message);
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    const expire = () => {
      setUser(null);
      cache.clear();
    };
    window.addEventListener("quizai-session-expired", expire);
    return () => {
      active = false;
      window.removeEventListener("quizai-session-expired", expire);
    };
  }, [cache]);
  const signIn = async (email: string, password: string) => {
    const result = await request<User>("/auth/login", "POST", {
      email,
      password,
    });
    cache.clear();
    setError("");
    setUser(result);
  };
  const signOut = async () => {
    await request("/auth/logout", "POST");
    setUser(null);
    cache.clear();
  };
  return (
    <Context.Provider value={{ user, loading, error, signIn, signOut }}>
      {children}
    </Context.Provider>
  );
}
