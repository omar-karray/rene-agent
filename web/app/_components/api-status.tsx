"use client";

import { useEffect, useState } from "react";

type Status =
  | { state: "loading" }
  | { state: "ok"; version: string }
  | { state: "error"; detail: string };

/** Calls the API through the same origin (`/api` is routed to copilot-api by Traefik). */
export function ApiStatus() {
  const [status, setStatus] = useState<Status>({ state: "loading" });

  useEffect(() => {
    const controller = new AbortController();
    fetch("/api/health", { signal: controller.signal, cache: "no-store" })
      .then(async (res) => {
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        const body = (await res.json()) as { version: string };
        setStatus({ state: "ok", version: body.version });
      })
      .catch((err: unknown) => {
        if (controller.signal.aborted) return;
        setStatus({ state: "error", detail: err instanceof Error ? err.message : String(err) });
      });
    return () => controller.abort();
  }, []);

  const label = {
    loading: "Vérification de l'API…",
    ok: status.state === "ok" ? `API joignable (v${status.version})` : "",
    error: status.state === "error" ? `API injoignable : ${status.detail}` : "",
  }[status.state];
  const dot = { loading: "bg-zinc-400", ok: "bg-emerald-500", error: "bg-red-500" }[status.state];

  return (
    <p className="flex items-center gap-2 text-sm text-zinc-700" data-testid="api-status" data-state={status.state}>
      <span className={`inline-block h-2.5 w-2.5 rounded-full ${dot}`} aria-hidden />
      {label}
    </p>
  );
}
