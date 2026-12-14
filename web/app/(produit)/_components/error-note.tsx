"use client";

import { useT } from "@/components/locale";
import { ApiError } from "@/lib/api";
import type { Dictionary } from "@/lib/i18n/fr";
import { cn } from "@/lib/utils";

const LIMIT_DETAIL = "provider limit";
const BUSY_DETAIL = "provider busy";

/** Plain words for an API error: the screen's own message for a status it expects, else a generic one by status. */
export function errorMessage(error: Error, t: Dictionary, byStatus: Partial<Record<number, string>> = {}): string {
  if (!(error instanceof ApiError)) return t.common.errors.unreachable; // fetch failed: no answer at all
  const own = byStatus[error.status];
  if (own) return own;
  const generic = t.common.errors;
  // the provider's rate limit or quota (rev 3): a 503 whose detail starts so (api `limits.LIMIT_DETAIL`)
  if (error.status === 503 && error.message.startsWith(LIMIT_DETAIL)) return generic.limit;
  if (error.status === 503 && error.message.startsWith(BUSY_DETAIL)) return generic.busy; // its capacity, not a quota
  if (error.status === 404) return generic.notFound;
  if (error.status === 409) return generic.conflict;
  if (error.status === 422) return generic.invalid;
  if (error.status === 502 || error.status === 503) return generic.model;
  return generic.unexpected(error.status);
}

/**
 * An API error in plain words, with the server's detail (English, technical) underneath for whoever needs it.
 * `tone="warn"` for an expected refusal (a run already going), red otherwise.
 */
export function ErrorNote({
  error,
  byStatus,
  tone = "bad",
  className,
}: {
  error: Error;
  byStatus?: Partial<Record<number, string>>;
  tone?: "bad" | "warn";
  className?: string;
}) {
  const t = useT();
  return (
    <div
      role="alert"
      className={cn(
        "rounded-md border px-3 py-2 text-sm",
        tone === "bad" ? "border-bad-line bg-bad-subtle text-bad" : "border-warn-line bg-warn-subtle text-warn",
        className,
      )}
    >
      <p>{errorMessage(error, t, byStatus)}</p>
      <p className="mt-0.5 text-xs opacity-75" lang="en">
        {t.common.technicalDetail} {error.message}
      </p>
    </div>
  );
}
