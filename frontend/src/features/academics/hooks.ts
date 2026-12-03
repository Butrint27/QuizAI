import { useQuery } from "@tanstack/react-query";
import { request } from "../../lib/client";
import type { AcademicContext, SchoolClass, Subject } from "./types";
export function useAcademics() {
  const classes = useQuery({
    queryKey: ["classes"],
    queryFn: () => request<SchoolClass[]>("/academics/classes"),
  });
  const subjects = useQuery({
    queryKey: ["subjects"],
    queryFn: () => request<Subject[]>("/academics/subjects"),
  });
  const context = useQuery({
    queryKey: ["context"],
    queryFn: () => request<AcademicContext>("/academics/context"),
  });
  return { classes, subjects, context };
}
