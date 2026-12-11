"use client";

import { useState, type ComponentProps, type ReactNode } from "react";
import { cn } from "@/lib/utils";

/*
 * The sign-in's fields (the auth kit): the console kit's field look (a calm border, a clear hover, a 2 px focus ring,
 * an error border) at the large control size, 36 px (h-9). The label is always above its input and tied to it.
 */

export const AUTH_INPUT =
  "h-9 w-full min-w-0 rounded-lg border border-input bg-background px-3 text-sm text-foreground shadow-none transition-[border-color,box-shadow] outline-none placeholder:text-muted-foreground hover:border-ring/50 focus-visible:border-ring focus-visible:ring-2 focus-visible:ring-ring/25 read-only:cursor-default aria-invalid:border-bad/50 aria-invalid:focus-visible:ring-bad/15 dark:bg-input/20 dark:aria-invalid:border-bad/60";

export const AUTH_LABEL = "text-xs font-medium text-foreground";

/** A labelled text field: the label above, the input under it. */
export function TextField({ id, label, className, ...input }: ComponentProps<"input"> & { id: string; label: string }) {
  return (
    <div className={cn("flex flex-col gap-1.5", className)} data-field={input.name}>
      <label htmlFor={id} className={AUTH_LABEL}>
        {label}
      </label>
      <input id={id} className={AUTH_INPUT} {...input} />
    </div>
  );
}

/**
 * The password field: its label, a quiet link on the same line (« Forgot password? »), and a word inside the input
 * that shows or hides what was typed (« Show » / « Hide »: words, not an eye icon). The toggle never submits and
 * keeps the caret where it was.
 */
export function PasswordField({
  id,
  label,
  aside,
  words,
  ...input
}: Omit<ComponentProps<"input">, "type"> & {
  id: string;
  label: string;
  aside?: ReactNode;
  words: { show: string; hide: string; showLabel: string; hideLabel: string };
}) {
  const [shown, setShown] = useState(false);
  return (
    <div className="flex flex-col gap-1.5" data-field={input.name}>
      <div className="flex items-baseline justify-between gap-3">
        <label htmlFor={id} className={AUTH_LABEL}>
          {label}
        </label>
        {aside}
      </div>
      <div className="relative">
        <input id={id} type={shown ? "text" : "password"} className={cn(AUTH_INPUT, "pr-20")} {...input} />
        <button
          type="button"
          aria-controls={id}
          aria-label={shown ? words.hideLabel : words.showLabel}
          aria-pressed={shown}
          onClick={() => setShown((s) => !s)}
          onMouseDown={(e) => e.preventDefault()}
          className="absolute inset-y-1 right-1 rounded-md px-2 text-xs font-medium text-muted-foreground transition-colors outline-none hover:text-foreground focus-visible:ring-2 focus-visible:ring-ring/40"
          data-password-toggle
        >
          {shown ? words.hide : words.show}
        </button>
      </div>
    </div>
  );
}
