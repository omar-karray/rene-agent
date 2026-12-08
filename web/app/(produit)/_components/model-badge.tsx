"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { HEADER_CONTROL } from "@/components/header-control";
import { useLocale, useT } from "@/components/locale";
import { api } from "@/lib/api";
import { useChatModel } from "@/lib/chat-model";
import { modelBadge } from "@/lib/health";
import { cn } from "@/lib/utils";
import { SYSTEM, isCurrent } from "../_lib/screens";
import { StatusDot } from "./status";

/**
 * Top-bar chip: which model René's chat answers on right now (the demo depends on it), as a health dot and « Local · gemma-4… ».
 * Quiet grey like the other controls, the dot carries the state; a problem also turns the words red. From 1280 px
 * the words show, narrower the dot alone (the full sentence is the link's name and its tooltip). Opens the system
 * status, where every service an answer depends on is checked; the model is switched in the settings (the gear).
 */
export function ModelBadge() {
  const locale = useLocale();
  const t = useT();
  const pathname = usePathname();
  const llm = useQuery({ queryKey: ["health", "llm"], queryFn: api.llmHealth, refetchInterval: 30_000 });
  const badge = modelBadge(llm.data, llm.isError, locale, useChatModel());
  const label = `${badge.text}. ${badge.title} ${t.shell.status}.`;
  const active = isCurrent(pathname, SYSTEM.etat.href);
  return (
    <Link
      href={SYSTEM.etat.href}
      title={label}
      aria-label={label}
      aria-current={active ? "page" : undefined}
      className={cn(
        HEADER_CONTROL,
        "min-w-8 gap-2 font-normal",
        active && "bg-muted text-foreground",
        badge.tone === "bad" && "text-bad hover:text-bad",
      )}
    >
      <StatusDot tone={badge.tone} className="size-2" />
      <span className="hidden max-w-60 truncate xl:inline">{badge.value}</span>
    </Link>
  );
}
