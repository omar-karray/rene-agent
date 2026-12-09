"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { actionTitle } from "@/lib/account";
import { api } from "@/lib/api";
import type { StorageBackend } from "@/lib/health";
import { cn } from "@/lib/utils";
import { READ_ONLY_HOVER, useCanAct } from "./can-act";

const BACKENDS: readonly { id: StorageBackend; label: string }[] = [
  { id: "s3", label: "S3" },
  { id: "local", label: "Local folder" },
];

/**
 * The storage backend (`PUT /storage/active`): where raw feedback and exports are archived, S3 (silo) or a folder of
 * the API's server, the fallback when S3 stops answering. The API's process state, not saved: `make demo-reset` puts
 * it back. It moved here from the PO's Réglages, which keep only what a PO uses.
 */
export function StorageSwitch() {
  const queryClient = useQueryClient();
  const canAct = useCanAct();
  const storage = useQuery({ queryKey: ["health", "storage"], queryFn: api.storageHealth, refetchInterval: 30_000 });
  const mutation = useMutation({
    mutationFn: api.setStorage,
    onSettled: () => {
      void queryClient.invalidateQueries({ queryKey: ["health", "storage"] });
      void queryClient.invalidateQueries({ queryKey: ["health"], exact: true });
    },
  });
  return (
    <section aria-labelledby="storage-switch" className="space-y-3 rounded-xl border bg-background p-4">
      <div className="space-y-1">
        <h2 id="storage-switch" className="text-sm font-semibold">
          Storage backend
        </h2>
        <p className="text-xs text-muted-foreground">
          Where raw feedback and exports are archived. Switch to the local folder if S3 stops answering; a restart or{" "}
          <code className="font-mono">make demo-reset</code> puts the default back.
        </p>
      </div>
      {storage.isPending ? (
        <Skeleton className="h-16" />
      ) : storage.isError ? (
        <p className="text-xs text-bad">{storage.error.message}</p>
      ) : (
        <div className="flex flex-wrap items-start gap-4">
          <div
            className="flex items-center gap-1 rounded-lg border bg-background p-1"
            role="group"
            aria-label="Storage"
          >
            {BACKENDS.map((b) => (
              <Button
                key={b.id}
                size="sm"
                variant={storage.data.active === b.id ? "default" : "ghost"}
                className={cn(!canAct && READ_ONLY_HOVER)}
                disabled={mutation.isPending || !canAct}
                title={actionTitle(canAct)}
                onClick={() => mutation.mutate(b.id)}
              >
                {b.label}
              </Button>
            ))}
          </div>
          <ul className="space-y-1 text-xs">
            {storage.data.backends.map((b) => (
              <li key={b.backend} className="flex flex-wrap items-baseline gap-x-2">
                <span
                  aria-hidden
                  className={cn("inline-block size-2 rounded-full", b.status === "ok" ? "bg-ok-dot" : "bg-bad-dot")}
                />
                <span className="font-medium">{BACKENDS.find((x) => x.id === b.backend)?.label}</span>
                <span className="font-mono break-all text-muted-foreground">{b.location}</span>
                <span className="text-muted-foreground">
                  {b.status}
                  {b.latency_ms !== null && ` · ${b.latency_ms} ms`}
                </span>
                {b.error && <span className="text-bad">{b.error}</span>}
              </li>
            ))}
          </ul>
        </div>
      )}
      {mutation.error && <p className="max-w-md text-xs text-bad">{mutation.error.message}</p>}
    </section>
  );
}
