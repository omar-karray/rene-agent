import type { ReactNode } from "react";

import { cn } from "@/lib/utils";

/**
 * The agent's voice: the violet left rule its answers carry, around a line its code wrote in its name (« Done: … »).
 * Neutral ink, no mark, no chip (the owner's pick S3, 2026-12-11): the rule says « the agent speaks »; only a model's
 * chip says « a model wrote this ».
 */
export const VOICE_RULE = "border-l-2 border-ai/40 pl-3";

export function VoiceRule({ children, className, lang }: { children: ReactNode; className?: string; lang?: string }) {
  return (
    <div data-slot="voice-rule" lang={lang} className={cn(VOICE_RULE, className)}>
      {children}
    </div>
  );
}
