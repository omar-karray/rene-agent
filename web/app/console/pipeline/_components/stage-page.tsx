"use client";

import { useQuery } from "@tanstack/react-query";
import { api } from "../../_lib/api";
import { PIPELINE_BY_ID, STAGE_BY_ID, type StageId } from "../../runs/actions";
import { Comparison } from "../../runs/comparison";
import { DataTab } from "../../runs/data-tab";
import { GraphTab } from "../../runs/graphs-tab";
import { PageTabs, type PageTab } from "../../runs/page-tabs";
import { Runner } from "../../runs/runner";
import { MAX_RUNS } from "../../runs/runs-page";
import { RunsTab } from "../../runs/runs-tab";

/**
 * One stage of the pipeline at its own address (TC.23, ADR-080; `STAGES` in `runs/actions.ts`): its actions with the
 * run going on when it is one of theirs, the comparison with the previous run when the stage keeps one, then its runs
 * only, its graph's diagram when it runs one, and what the data holds (Analysis). The four pages are this component
 * with another stage: the pieces are the ones the Runs page was built from, not copies.
 */
export function StagePage({ id }: { id: StageId }) {
  const stage = STAGE_BY_ID[id];
  // The API has no graph filter: the stage's runs are picked from as many as it returns (a busy chat pushes them out).
  const runs = useQuery({ queryKey: ["runs", MAX_RUNS], queryFn: () => api.runs(MAX_RUNS), refetchInterval: 10_000 });
  const usesModel = stage.actions.some((a) => PIPELINE_BY_ID[a].usesModel);
  const tabs: PageTab[] = [{ id: "runs", label: "Runs", content: <RunsTab runs={runs} linked={null} only={stage.actions} /> }];
  if (stage.graph) tabs.push({ id: "graph", label: "Graph", content: <GraphTab name={stage.graph} runs={runs.data} /> });
  if (id === "analysis") tabs.push({ id: "data", label: "Data", content: <DataTab /> });

  return (
    <div className="space-y-6">
      <div className="space-y-1">
        <h1 className="text-xl font-semibold tracking-tight">{stage.label}</h1>
        <p className="text-sm text-muted-foreground">
          {stage.blurb}
          {usesModel && (
            <>
              {" "}
              <span className="text-ai">Violet</span> marks what the model wrote; counts are computed by code.
            </>
          )}
        </p>
      </div>

      <Runner runs={runs} stage={stage} />

      {stage.compared && <Comparison graph={stage.compared} />}

      <PageTabs runs={runs} tabs={tabs} />
    </div>
  );
}
