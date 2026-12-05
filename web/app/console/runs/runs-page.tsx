"use client";

import { useQuery } from "@tanstack/react-query";
import { RefreshCw } from "lucide-react";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { cn } from "@/lib/utils";
import { api } from "../_lib/api";
import { Comparison } from "./comparison";
import { DataTab } from "./data-tab";
import { GraphsTab } from "./graphs-tab";
import { Runner } from "./runner";
import { RunsTab, type LinkedRun } from "./runs-tab";

/** The tabs under the runner; the open one is `?tab=` (kept on reload, linkable), Runs by default. */
const TABS = [
  { id: "runs", label: "Runs" },
  { id: "graphs", label: "Graphs" },
  { id: "data", label: "Data" },
] as const;
type Tab = (typeof TABS)[number]["id"];
const isTab = (value: string | null): value is Tab => TABS.some((t) => t.id === value);
const RECENT_RUNS = 30;
const MAX_RUNS = 200; // the API's bound (console_graphs.MAX_RUNS)

/** `?run=61&node=read_feedback` (`runHref`): the run to open in the Runs tab, and the node whose calls to show. */
function linkedRun(params: Pick<URLSearchParams, "get">): LinkedRun | null {
  const run = Number(params.get("run"));
  return Number.isInteger(run) && run > 0 ? { run, node: params.get("node") } : null;
}

/**
 * The runner page (TC.6, TC.9): launch the pipeline's actions and the checks at the top, the comparison of the latest
 * runs with the previous ones, then what they did (Runs), the graphs they run
 * (Graphs) and what the data now holds, themes René named included (Data). Runs refresh every 10 s; the runner and
 * the Graphs tab share the same runs query.
 */
export function RunsPage() {
  const params = useSearchParams();
  const router = useRouter();
  const pathname = usePathname();
  const requested = params.get("tab");
  const tab: Tab = isTab(requested) ? requested : "runs";
  const linked = linkedRun(params);
  // A link to a run (from a prompt's calls) may name an older one: then the list reaches back as far as the API allows.
  const limit = linked ? MAX_RUNS : RECENT_RUNS;
  const runs = useQuery({ queryKey: ["runs", limit], queryFn: () => api.runs(limit), refetchInterval: 10_000 });

  const select = (value: string) => {
    const next = new URLSearchParams(params);
    if (value === "runs") next.delete("tab");
    else next.set("tab", value);
    const query = next.toString();
    router.replace(query ? `${pathname}?${query}` : pathname, { scroll: false });
  };

  return (
    <div className="space-y-6">
      <div className="space-y-1">
        <h1 className="text-xl font-semibold tracking-tight">Runs</h1>
        <p className="text-sm text-muted-foreground">
          Seed, ingest, reset what René derived, analyze, prioritize, check the stack; how the latest runs compare with
          the ones before; then what each run did node by node, the graphs as LangGraph describes them, and what the data
          now holds.{" "}
          <span className="text-ai">Violet</span> marks what the model wrote; counts are computed by code.
        </p>
      </div>

      <Runner runs={runs} />

      <Comparison />

      <Tabs value={tab} onValueChange={select} className="gap-4">
        <div className="flex items-center gap-3 border-b">
          <TabsList variant="line" className="-mb-px h-9">
            {TABS.map((t) => (
              <TabsTrigger key={t.id} value={t.id} className="px-3">
                {t.label}
              </TabsTrigger>
            ))}
          </TabsList>
          <span className="ml-auto inline-flex items-center gap-1 text-xs text-muted-foreground">
            <RefreshCw className={cn("size-3", runs.isFetching && "animate-spin")} aria-hidden />
            {runs.dataUpdatedAt ? new Date(runs.dataUpdatedAt).toLocaleTimeString() : "loading"}
          </span>
        </div>
        <TabsContent value="runs">
          <RunsTab runs={runs} linked={linked} />
        </TabsContent>
        <TabsContent value="graphs">
          <GraphsTab runs={runs.data} />
        </TabsContent>
        <TabsContent value="data">
          <DataTab />
        </TabsContent>
      </Tabs>
    </div>
  );
}
