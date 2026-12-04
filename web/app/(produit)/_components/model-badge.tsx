"use client";

import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { HEADER_CONTROL } from "@/components/header-control";
import { useLocale } from "@/components/locale";
import { api } from "@/lib/api";
import { modelBadge } from "@/lib/health";
import { cn } from "@/lib/utils";
import { StatusDot } from "./status";

/**
 * Top-bar chip: which model answers right now (the demo depends on it), as a health dot and « Local · gemma-4… ».
 * Quiet grey like the other controls, the dot carries the state; a problem also turns the words red. From 1280 px
 * the words show, narrower the dot alone (the full sentence is the link's name and its tooltip). Links to the
 * settings, where the model is switched.
 */
export function ModelBadge() {
  const locale = useLocale();
  const llm = useQuery({ queryKey: ["health", "llm"], queryFn: api.llmHealth, refetchInterval: 30_000 });
  const badge = modelBadge(llm.data, llm.isError, locale);
  return (
    <Link
      href="/reglages"
      title={`${badge.text}. ${badge.title}`}
      aria-label={`${badge.text}. ${badge.title}`}
      className={cn(HEADER_CONTROL, "min-w-8 gap-2 font-normal", badge.tone === "bad" && "text-bad hover:text-bad")}
    >
      <StatusDot tone={badge.tone} className="size-2" />
      <span className="hidden max-w-60 truncate xl:inline">{badge.value}</span>
    </Link>
  );
}
