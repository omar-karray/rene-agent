"use client";

import { useQuery } from "@tanstack/react-query";
import { useMemo } from "react";
import { catalogId } from "@/components/kit/console/catalog";
import { ModelsPage, type EmbeddingModel } from "@/components/kit/console/models";
import { usedByIndex } from "@/components/kit/console/views";
import { api, type EmbeddingsView } from "../../_lib/api";
import { graphModel, useModels } from "../../_components/model-picker";
import { RENE_GRAPHS, RENE_HOST_WORDS } from "../rene";

/*
 * Settings → Models (ADR-121): the kit's catalog page with René's own pieces. « Used by » comes from the assignments
 * (`GET /console/models`, the model each graph's next run calls, named as Assignments names it); the Embeddings
 * section lists the embedding model from the environment's view (`GET /console/providers`), read-only.
 */

export function ModelsSettings() {
  const models = useModels();
  const env = useQuery({ queryKey: ["console", "providers"], queryFn: api.providers });
  const usedBy = useMemo(() => {
    const view = models.data;
    if (!view) return new Map<string, string[]>();
    return usedByIndex(
      view.graphs.map((g) => ({
        name: RENE_GRAPHS[g.graph]?.name ?? g.graph,
        model: catalogId(g.provider, graphModel(g, view)),
      })),
    );
  }, [models.data]);
  return (
    <ModelsPage
      words={RENE_HOST_WORDS}
      usedBy={(id) => usedBy.get(id) ?? []}
      embeddings={env.data ? [embeddingModel(env.data.embeddings)] : undefined}
    />
  );
}

/** The embedding model as the Models page lists it: where it runs and its backend. */
function embeddingModel(e: EmbeddingsView): EmbeddingModel {
  const provider = e.backend === "local" ? "In process" : e.server === "own" ? "Embeddings server" : "Self-hosted LLM's server";
  return {
    id: e.model,
    provider,
    details: [e.backend === "local" ? "fastembed, in process" : "model server", ...(e.base_url ? [e.base_url] : [])],
  };
}
