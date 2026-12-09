"use client";

import { useQuery } from "@tanstack/react-query";
import { useRouter, useSearchParams } from "next/navigation";
import { useEffect } from "react";
import { api } from "../_lib/api";
import { STAGE_BY_ID } from "./actions";
import { GraphsTab } from "./graphs-tab";
import { PageTabs } from "./page-tabs";
import { LivePanel } from "./runner";
import { RunsTab, type LinkedRun } from "./runs-tab";

export const RECENT_RUNS = 30;
export const MAX_RUNS = 200; // the API's bound (console.graphs.MAX_RUNS)

/** The old Data tab (TC.9) lives on Pipeline → Analysis since TC.23: `?tab=data` links land there. */
const DATA_HREF = `${STAGE_BY_ID.analysis.href}?tab=data`;

/** `?run=61&node=read_feedback` (`runHref`): the run to open in the Runs tab, and the node whose calls to show. */
function linkedRun(params: Pick<URLSearchParams, "get">): LinkedRun | null {
  const run = Number(params.get("run"));
  return Number.isInteger(run) && run > 0 ? { run, node: params.get("node") } : null;
}

/**
 * The Runs page (TC.6, TC.9; slimmed to the history by TC.23): the run going on, followed live wherever it was
 * started, then every run of every graph (Runs) and the graphs as LangGraph describes them (Graphs). The actions, the
 * comparison and the Data tab moved to the stage pages under Pipeline; the checks to Pipeline → Utilities. Runs refresh
 * every 10 s.
 */
export function RunsPage() {
  const params = useSearchParams();
  const router = useRouter();
  const toData = params.get("tab") === "data";
  useEffect(() => {
    if (toData) router.replace(DATA_HREF);
  }, [toData, router]);
  const linked = linkedRun(params);
  // A link to a run (from a prompt's calls) may name an older one: then the list reaches back as far as the API allows.
  const limit = linked ? MAX_RUNS : RECENT_RUNS;
  const runs = useQuery({ queryKey: ["runs", limit], queryFn: () => api.runs(limit), refetchInterval: 10_000 });
  if (toData) return null;

  return (
    <div className="space-y-6">
      <div className="space-y-1">
        <h1 className="text-xl font-semibold tracking-tight">Runs</h1>
        <p className="text-sm text-muted-foreground">
          Every run of every graph, from every source: the one going on followed live, then what each did node by node,
          and the graphs as LangGraph describes them. The actions are on the Pipeline pages.{" "}
          <span className="text-ai">Violet</span> marks what the model wrote; counts are computed by code.
        </p>
      </div>

      <LivePanel />

      <PageTabs
        runs={runs}
        tabs={[
          { id: "runs", label: "Runs", content: <RunsTab runs={runs} linked={linked} /> },
          { id: "graphs", label: "Graphs", content: <GraphsTab runs={runs.data} /> },
        ]}
      />
    </div>
  );
}
