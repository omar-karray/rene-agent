"use client";

import { useQuery } from "@tanstack/react-query";
import { benchApi, type Grade } from "../api";

const NO_SCALE: Grade[] = [];

/** The PO's scale (`GET /console/bench/grades`: each grade's emoji and word), read once per visit and shared by every
 * picker and every count of the page; empty until it is read. Declared once, in api/app/bench/grade.py. */
export function useGradeScale(): Grade[] {
  return useQuery({ queryKey: ["bench", "grades"], queryFn: benchApi.grades, staleTime: Infinity }).data ?? NO_SCALE;
}
