"use client";

import { useQueryClient } from "@tanstack/react-query";
import { Lock } from "lucide-react";
import type { ComponentProps, ReactNode } from "react";
import { Button } from "@/components/ui/button";
import { actionTitle } from "@/lib/account";
import { cn } from "@/lib/utils";
import { READ_ONLY_HOVER } from "../../_components/can-act";
import { StatusDot } from "../../_components/status";
import type { Connection, ConnectionStatus, Privacy } from "../../_lib/api";

/*
 * The pieces Settings → Providers, Models and a model's page share (ADR-121): a fact row, the privacy mark, a
 * connection test's result, a write button greyed for a reader (ADR-107), and the queries a write refreshes.
 */

/** The query keys of the catalog: every write refreshes them, and the assignments' greyed options with them. */
export const LLM_KEYS = {
  providers: ["console", "llm", "providers"],
  models: ["console", "llm", "models"],
  quirks: ["console", "llm", "quirks"],
  model: (id: string) => ["console", "llm", "model", id],
  connection: (provider: string) => ["console", "llm", "connection", provider],
} as const;

/** After a write: the providers, the catalog, one model's page, and the assignments (`GET /console/models`). */
export function useRefreshCatalog() {
  const queryClient = useQueryClient();
  return () =>
    Promise.all([
      queryClient.invalidateQueries({ queryKey: ["console", "llm"] }),
      queryClient.invalidateQueries({ queryKey: ["console", "models"] }),
    ]);
}

/** The console's small native select and inputs (same as the workbench's). */
export const SELECT =
  "h-7 rounded-md border bg-background px-1.5 text-xs outline-none focus-visible:ring-2 focus-visible:ring-ring/50 disabled:opacity-50";
export const FIELD = "h-7 text-xs md:text-xs";

export function Fact({ term, mono, children }: { term: string; mono?: boolean; children: ReactNode }) {
  return (
    <>
      <dt className="text-muted-foreground">{term}</dt>
      <dd className={mono ? "min-w-0 font-mono break-all" : "min-w-0"}>{children}</dd>
    </>
  );
}

/** Third-party: a padlock and « masked » (every call pseudonymised, rule 12); self-hosted: the text stays with us. */
export function PrivacyMark({ privacy, masked }: { privacy: Privacy; masked: boolean }) {
  if (privacy === "self_hosted") return <span>self-hosted · not masked: the text stays on a server we run</span>;
  return (
    <span className="inline-flex items-center gap-1">
      <Lock className="size-3" aria-hidden />
      third-party · {masked ? "masked" : "not masked"}
    </span>
  );
}

const CONNECTION_STATUS: Record<ConnectionStatus, "ok" | "degraded" | "down"> = {
  ok: "ok",
  not_openai: "degraded",
  refused: "down",
  unreachable: "down",
};

/** « Test connection »'s answer: status, latency, why, and the ids the provider serves. */
export function ConnectionResult({ result: r }: { result: Connection }) {
  return (
    <div className="w-full space-y-1.5 text-xs" aria-live="polite">
      <p className="flex flex-wrap items-center gap-x-2">
        <StatusDot status={CONNECTION_STATUS[r.status]} className="size-2" />
        <span className="font-medium">{r.status.replace("_", " ")}</span>
        {r.latency_ms !== null && <span className="text-muted-foreground">{r.latency_ms} ms</span>}
        {r.detail && <span className="text-muted-foreground">{r.detail}</span>}
      </p>
      {r.served.length > 0 && (
        <details className="text-muted-foreground">
          <summary className="cursor-pointer">
            {r.served.length} models served · {r.served.filter((s) => s.in_catalog).length} in the catalog
          </summary>
          <ul className="mt-1 space-y-0.5">
            {r.served.map((s) => (
              <li key={s.id} className="flex flex-wrap gap-x-2">
                <span className="font-mono break-all">{s.id}</span>
                {s.in_catalog && <span className="text-ok">in the catalog</span>}
              </li>
            ))}
          </ul>
        </details>
      )}
    </div>
  );
}

/** A console write: greyed for a reader with why on hover (ADR-107); the API refuses it anyway. */
export function WriteButton({
  canAct,
  title,
  className,
  disabled,
  ...props
}: ComponentProps<typeof Button> & { canAct: boolean }) {
  return (
    <Button
      size="sm"
      variant="outline"
      {...props}
      disabled={!canAct || disabled}
      title={actionTitle(canAct, title)}
      className={cn(!canAct && READ_ONLY_HOVER, className)}
    />
  );
}

/** A mutation's error, in the console's red. */
export function ErrorLine({ error }: { error: Error | null }) {
  return error ? <p className="text-xs text-bad">{error.message}</p> : null;
}
