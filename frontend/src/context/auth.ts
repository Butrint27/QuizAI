import { createContext, useContext } from "react";
export type User = {
  id: string;
  first_name: string;
  last_name: string;
  email: string;
  role: "teacher" | "student";
};
type Auth = {
  user: User | null;
  loading: boolean;
  error: string;
  signIn: (email: string, password: string) => Promise<void>;
  signOut: () => Promise<void>;
};
export const Context = createContext<Auth | null>(null);
export function useAuth() {
  const value = useContext(Context);
  if (!value) throw new Error("Auth provider missing");
  return value;
}
