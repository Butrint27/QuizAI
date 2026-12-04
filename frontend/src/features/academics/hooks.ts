import { useQuery } from "@tanstack/react-query";
import { api } from "../../api/client";
import { useAuth } from "../auth/context";
import type { Catalog } from "./types";
export function useCatalog() {
  const { user } = useAuth();
  return useQuery({
    queryKey: ["catalog", user?.id],
    queryFn: () => api<Catalog>("/academics/catalog"),
    enabled: user?.role === "teacher",
    refetchInterval: 5000,
    refetchIntervalInBackground: false,
  });
}
