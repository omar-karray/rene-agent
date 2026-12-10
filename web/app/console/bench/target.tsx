"use client";

/** The one place the bench's pages meet René (ADR-120): his renderer, provided to every bench page. */
import type { ReactNode } from "react";
import { TargetProvider } from "@/components/bench/target";
import { RENE } from "./rene/renderer";

export function BenchTarget({ children }: { children: ReactNode }) {
  return <TargetProvider renderer={RENE}>{children}</TargetProvider>;
}
