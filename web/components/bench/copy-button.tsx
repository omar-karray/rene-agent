"use client";

import { Check, Copy } from "lucide-react";
import { useEffect, useState, type ReactNode } from "react";
import { Button } from "@/components/ui/button";
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";
import { cn } from "@/lib/utils";
import { BENCH } from "./dictionary";

/*
 * The bench's small copy button (a session's name, a set id, a question): an icon, its words in a tooltip and its
 * aria-label, and « Copied » with a check mark for a moment once the text is in the clipboard. Moved from the old
 * workbench (ADR-120).
 */

const COPIED_MS = 1500;

export function CopyButton({ text, label, className, children }: { text: string; label: string; className?: string; children?: ReactNode }) {
  const [copied, setCopied] = useState(false);
  useEffect(() => {
    if (!copied) return;
    const timer = setTimeout(() => setCopied(false), COPIED_MS);
    return () => clearTimeout(timer);
  }, [copied]);
  const words = copied ? BENCH.common.copied : label;
  const copy = () =>
    void navigator.clipboard
      .writeText(text)
      .then(() => setCopied(true))
      .catch(() => undefined); // the clipboard refused (permissions): nothing to say
  return (
    <Tooltip>
      <TooltipTrigger asChild>
        <Button
          type="button"
          variant="ghost"
          size={children ? "sm" : "icon-xs"}
          aria-label={words}
          onClick={(e) => {
            e.stopPropagation();
            copy();
          }}
          className={cn("shrink-0 text-muted-foreground hover:text-foreground", className)}
        >
          {copied ? <Check className="text-ok" aria-hidden /> : <Copy aria-hidden />}
          {children}
        </Button>
      </TooltipTrigger>
      <TooltipContent side="bottom">{words}</TooltipContent>
    </Tooltip>
  );
}
