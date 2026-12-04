"use client";

import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { useLocale } from "@/components/locale";
import { api } from "@/lib/api";
import { modelBadge } from "@/lib/health";
import { StatusPill } from "./status";

/** Header badge: which model answers right now (the demo depends on it). Links to the settings, where it is switched. */
export function ModelBadge() {
  const locale = useLocale();
  const llm = useQuery({ queryKey: ["health", "llm"], queryFn: api.llmHealth, refetchInterval: 30_000 });
  const badge = modelBadge(llm.data, llm.isError, locale);
  return (
    <Link href="/reglages" title={badge.title} aria-label={`${badge.text}. ${badge.title}`} className="rounded-full">
      <StatusPill tone={badge.tone} label={badge.text} className="max-w-80 py-1 hover:brightness-95" />
    </Link>
  );
}
