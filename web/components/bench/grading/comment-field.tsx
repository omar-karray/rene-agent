"use client";

import type { KeyboardEvent } from "react";
import { cn } from "@/lib/utils";
import { ActionHint } from "../action-hint";

/** What the save keys do in a field the bench saves: Cmd/Ctrl+Enter saves now, Esc goes back to the saved text. Shared
 * by the comment and the question's notes. */
export function saveKeys(commit: () => void, revert: () => void) {
  return (e: KeyboardEvent<HTMLInputElement | HTMLTextAreaElement>) => {
    if (e.key === "Enter" && (e.metaKey || e.ctrlKey)) {
      e.preventDefault();
      commit();
    } else if (e.key === "Escape") {
      e.preventDefault();
      e.stopPropagation();
      revert();
    }
    // The grade keys belong to the row, never to a field being typed in.
    e.stopPropagation();
  };
}

/** The comment beside the grade: one line, saved as the PO pauses, on blur, on Cmd/Ctrl+Enter; Esc reverts. */
export function CommentField({
  value,
  readOnly,
  title,
  placeholder,
  label,
  onChange,
  onCommit,
  onRevert,
  className,
}: {
  value: string;
  readOnly: boolean;
  title?: string;
  placeholder: string;
  label: string;
  onChange: (value: string) => void;
  onCommit: () => void;
  onRevert: () => void;
  className?: string;
}) {
  return (
    <ActionHint hint={title ?? null}>
    <input
      value={value}
      readOnly={readOnly}
      onChange={(e) => onChange(e.target.value)}
      onBlur={onCommit}
      onKeyDown={saveKeys(onCommit, onRevert)}
      onClick={(e) => e.stopPropagation()}
      placeholder={placeholder}
      aria-label={label}
      maxLength={2000}
      className={cn(
        "h-6 min-w-0 flex-1 rounded border bg-background px-1.5 text-[11px] outline-none focus-visible:ring-2 focus-visible:ring-ring/50",
        className,
      )}
    />
    </ActionHint>
  );
}
