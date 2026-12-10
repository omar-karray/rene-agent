"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ChevronRight } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { GeneratorMark } from "@/components/generated";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { useCanAct } from "@/app/console/_components/can-act";
import { QueryError } from "@/app/console/_components/status";
import { SETS_KEY } from "@/components/bench/sets/api";
import { cn } from "@/lib/utils";
import { reneSetsApi, type SetSettings } from "./api";
import { GeneratorForm } from "./generator-form";
import { RENE_SETS } from "./words";

const W = RENE_SETS.generator;
const JOB_KEY = [...SETS_KEY, "job"] as const;

/**
 * René's generator on the Sets page: folded under one line until the PO opens it (open by itself while a set is being
 * written). Its options, its one job polled while it runs, the start; the sets' list is read again when the job ends,
 * so the new set appears in it.
 */
export function ReneGenerator() {
  const queryClient = useQueryClient();
  const canAct = useCanAct();
  const [opened, setOpened] = useState<boolean | null>(null);
  const options = useQuery({ queryKey: [...SETS_KEY, "options"], queryFn: reneSetsApi.options });
  const job = useQuery({
    queryKey: JOB_KEY,
    queryFn: reneSetsApi.job,
    refetchInterval: (q) => (q.state.data?.running ? 700 : false),
  });
  const start = useMutation({
    mutationFn: (settings: SetSettings) => reneSetsApi.start(settings),
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: JOB_KEY }),
  });

  // The job just ended: the list is read again (a set written appears; a failure changes nothing but costs one read).
  const running = job.data?.running ?? false;
  const wasRunning = useRef(running);
  useEffect(() => {
    if (wasRunning.current && !running) void queryClient.invalidateQueries({ queryKey: [...SETS_KEY, "sets"] });
    wasRunning.current = running;
  }, [running, queryClient]);

  const open = opened ?? running;
  return (
    <section aria-label={W.title} className="rounded-xl border bg-background">
      <header className="flex items-center gap-2 px-3 py-2">
        <Button
          type="button"
          variant="ghost"
          size="icon-sm"
          aria-expanded={open}
          aria-controls="rene-set-generator"
          aria-label={open ? W.fold : W.unfold}
          title={open ? W.fold : W.unfold}
          onClick={() => setOpened(!open)}
          className="text-muted-foreground"
        >
          <ChevronRight aria-hidden className={cn("transition-transform motion-reduce:transition-none", open && "rotate-90")} />
        </Button>
        <GeneratorMark />
        <h2 className="text-sm font-semibold">{W.title}</h2>
      </header>
      <div id="rene-set-generator" hidden={!open} className="border-t p-3">
        {options.error ? (
          <QueryError error={options.error} />
        ) : options.data ? (
          <GeneratorForm
            options={options.data}
            job={job.data}
            starting={start.isPending}
            canAct={canAct}
            error={start.error?.message ?? null}
            onStart={(settings) => start.mutate(settings)}
          />
        ) : (
          <Skeleton className="h-64" aria-label={W.loading} />
        )}
      </div>
    </section>
  );
}
