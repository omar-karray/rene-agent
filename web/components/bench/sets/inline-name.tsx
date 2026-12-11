"use client";

import { useEffect, useRef, useState } from "react";
import { INPUT } from "@/components/kit/console/fields";
import { cn } from "@/lib/utils";

/*
 * A name edited in place (a folder, a set's title), inside the sets dialog: Enter saves, Esc cancels, a blur saves
 * when the name changed. The dialog's body is a form whose Enter submits its primary and whose Esc closes it: Enter
 * is kept here (prevented), and Esc is caught on `window` in the capture phase, before Radix's own listener on the
 * document, and marked handled so the dialog stays open.
 */

export function InlineName({
  value,
  label,
  maxLength,
  pending = false,
  error = null,
  hint,
  onSave,
  onCancel,
  className,
}: {
  value: string;
  label: string;
  maxLength?: number;
  pending?: boolean;
  /** The API's refusal, shown under the field. */
  error?: string | null;
  hint?: string;
  onSave: (name: string) => void;
  onCancel: () => void;
  className?: string;
}) {
  const [name, setName] = useState(value);
  const ref = useRef<HTMLInputElement>(null);
  const cancel = useRef(onCancel);
  useEffect(() => {
    cancel.current = onCancel;
  }, [onCancel]);
  useEffect(() => {
    ref.current?.focus();
    ref.current?.select();
    const onKey = (e: KeyboardEvent) => {
      if (e.key !== "Escape" || document.activeElement !== ref.current) return;
      e.preventDefault(); // Radix reads it as handled: the dialog stays
      e.stopPropagation();
      cancel.current();
    };
    window.addEventListener("keydown", onKey, true);
    return () => window.removeEventListener("keydown", onKey, true);
  }, []);
  const save = () => {
    const clean = name.trim().replace(/\s+/g, " ");
    if (clean === "" || clean === value) onCancel();
    else onSave(clean);
  };
  return (
    <span className={cn("flex min-w-0 flex-1 flex-col gap-1", className)}>
      <input
        ref={ref}
        value={name}
        maxLength={maxLength}
        aria-label={label}
        aria-invalid={error ? true : undefined}
        disabled={pending}
        onChange={(e) => setName(e.target.value)}
        onKeyDown={(e) => {
          if (e.key === "Enter") {
            e.preventDefault(); // not the dialog's primary
            save();
          }
        }}
        onBlur={() => !pending && !error && save()}
        onClick={(e) => e.stopPropagation()}
        onDoubleClick={(e) => e.stopPropagation()}
        className={cn(INPUT, "h-7 w-full text-sm")}
      />
      {error ? (
        <span role="alert" className="text-[11px] text-bad">
          {error}
        </span>
      ) : (
        hint && <span className="text-[11px] text-muted-foreground">{hint}</span>
      )}
    </span>
  );
}
