"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { Skeleton } from "@/components/ui/skeleton";
import { QueryError } from "../_components/status";
import { generateApi, type GenerateSettings } from "./api";
import { BatchReview } from "./batch-review";
import { GenerateForm } from "./generate-form";

/*
 * « Generate » (TC.7, ADR-050): a dev tool outside René. The generator drafts fictional Cadenza feedback from the
 * canon on the cloud model; the owner reviews each item here, loads the accepted ones into their channels, then
 * runs Ingest from the Runs page. Batches and their review state are files (`seed/generated/`).
 */

export function GeneratePage() {
  const queryClient = useQueryClient();
  const options = useQuery({ queryKey: ["generate", "options"], queryFn: generateApi.options });
  const job = useQuery({
    queryKey: ["generate", "job"],
    queryFn: generateApi.job,
    refetchInterval: (q) => (q.state.data?.running ? 700 : false),
  });
  const batches = useQuery({ queryKey: ["generate", "batches"], queryFn: generateApi.batches });
  const [picked, setPicked] = useState<string | null>(null);
  const batchId = picked ?? batches.data?.[0]?.batch ?? null;
  const batch = useQuery({
    queryKey: ["generate", "batch", batchId],
    queryFn: () => generateApi.batch(batchId as string),
    enabled: batchId !== null,
  });

  const start = useMutation({
    mutationFn: (settings: GenerateSettings) => generateApi.start(settings),
    onSuccess: () => {
      setPicked(null); // the newest batch: the one this run writes, once it is listed
      void queryClient.invalidateQueries({ queryKey: ["generate", "job"] });
    },
  });

  // When a generation has written a batch the list does not hold yet, the list is read again: it comes first.
  const written = job.data && !job.data.running && !job.data.error ? job.data.batch : null;
  const unlisted = written !== null && batches.data !== undefined && !batches.data.some((b) => b.batch === written);
  useEffect(() => {
    if (unlisted) void queryClient.invalidateQueries({ queryKey: ["generate", "batches"] });
  }, [unlisted, queryClient]);

  if (options.error) return <QueryError error={options.error} />;

  return (
    <div className="space-y-4">
      <div className="space-y-1">
        <h1 className="flex items-center gap-2 text-xl font-semibold tracking-tight">
          Generate
          <span className="rounded border border-dashed px-1.5 py-0.5 font-mono text-[10px] font-normal text-muted-foreground">
            dev tool · outside René
          </span>
        </h1>
        <p className="max-w-3xl text-sm text-muted-foreground">
          Drafts more fictional Cadenza feedback from the canon (world, wiki, writing guide) on the cloud model. It never
          reads René&apos;s data and never changes the wiki or Cadenza&apos;s features; new companies and people are invented
          on <code className="font-mono text-xs">.test</code> domains. Review each item, load the accepted ones into their
          channels, then run Ingest.
        </p>
      </div>

      {options.data ? (
        <GenerateForm
          options={options.data}
          job={job.data}
          starting={start.isPending}
          error={start.error?.message ?? null}
          onStart={(settings) => start.mutate(settings)}
        />
      ) : (
        <Skeleton className="h-72" />
      )}

      {batches.error && <QueryError error={batches.error} />}
      {batch.error && <QueryError error={batch.error} />}
      {batches.data?.length === 0 && (
        <p className="rounded-xl border border-dashed px-4 py-6 text-center text-sm text-muted-foreground">
          No batch yet. Generate one above; it is written to <code className="font-mono text-xs">seed/generated/</code>.
        </p>
      )}
      {batch.data && batches.data && <BatchReview key={batch.data.batch} batch={batch.data} summaries={batches.data} onPick={setPicked} />}
      {batchId && !batch.data && !batch.error && <Skeleton className="h-96" />}
    </div>
  );
}
