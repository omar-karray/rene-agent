"use client";

import { useMutation } from "@tanstack/react-query";
import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import { llmApi, type ModelFileImport } from "../../_lib/api";
import { useCanAct } from "../../_components/can-act";
import { ErrorLine, useRefreshCatalog, WriteButton } from "../_parts/llm";

/*
 * The model file (ADR-121, `kit/llm/model_file.py`): the catalog as YAML, to carry it from one stack to another.
 * « Export » downloads `models.yaml` (providers and models, never a key: a console key stays sealed where it was set);
 * « Import » sends a file back, an upsert that never deletes, and says what it added and changed.
 */

const MAX_BYTES = 256_000; // the API's bound

export function ModelFile() {
  const canAct = useCanAct();
  const refresh = useRefreshCatalog();
  const [yaml, setYaml] = useState("");
  const download = useMutation({
    mutationFn: async () => {
      const text = await llmApi.exportModelFile();
      const url = URL.createObjectURL(new Blob([text], { type: "application/yaml" }));
      const link = document.createElement("a");
      link.href = url;
      link.download = "models.yaml";
      link.click();
      URL.revokeObjectURL(url);
    },
  });
  const upload = useMutation({ mutationFn: () => llmApi.importModelFile(yaml), onSettled: refresh });
  const tooBig = new Blob([yaml]).size > MAX_BYTES;

  return (
    <section className="space-y-3 rounded-xl border bg-background p-4 text-xs" aria-label="Model file">
      <header className="flex flex-wrap items-center gap-2">
        <h2 className="text-sm font-medium">Model file</h2>
        <Button size="sm" variant="outline" onClick={() => download.mutate()} disabled={download.isPending}>
          {download.isPending ? "Exporting…" : "Export model file"}
        </Button>
        <span className="text-muted-foreground">models.yaml: providers and models, never a key</span>
      </header>
      <ErrorLine error={download.error} />
      <div className="space-y-2">
        <label className="flex flex-wrap items-center gap-2">
          <span>Import a model file</span>
          <input
            type="file"
            accept=".yaml,.yml,application/yaml,text/yaml"
            className="text-xs file:mr-2 file:rounded-md file:border file:bg-background file:px-2 file:py-1 file:text-xs"
            onChange={async (e) => {
              const file = e.target.files?.[0];
              upload.reset();
              setYaml(file ? await file.text() : "");
            }}
          />
        </label>
        <Textarea
          value={yaml}
          onChange={(e) => setYaml(e.target.value)}
          placeholder="or paste its YAML here"
          spellCheck={false}
          className="max-h-72 min-h-20 font-mono text-xs md:text-xs"
        />
        <div className="flex flex-wrap items-center gap-2">
          <WriteButton
            canAct={canAct}
            variant="default"
            disabled={yaml.trim() === "" || tooBig || upload.isPending}
            onClick={() => upload.mutate()}
          >
            {upload.isPending ? "Importing…" : "Import"}
          </WriteButton>
          <span className="text-muted-foreground">
            {tooBig ? "Over 256 kB: the API refuses it." : "Adds and updates; never deletes. Environment providers keep their .env definition."}
          </span>
        </div>
        <ErrorLine error={upload.error} />
        {upload.data && <ImportSummary summary={upload.data} />}
      </div>
    </section>
  );
}

function ImportSummary({ summary: s }: { summary: ModelFileImport }) {
  const lines: [string, string[]][] = [
    ["Providers added", s.providers_added],
    ["Providers updated", s.providers_updated],
    ["Providers kept as in .env", s.providers_skipped],
    ["Models added", s.models_added],
    ["Models updated", s.models_updated],
  ];
  const empty = lines.every(([, ids]) => ids.length === 0);
  return (
    <dl className="grid grid-cols-[11rem_1fr] gap-x-3 gap-y-1" aria-live="polite">
      {empty ? (
        <dd className="col-span-2 text-muted-foreground">Nothing to change: the catalog already holds this file.</dd>
      ) : (
        lines
          .filter(([, ids]) => ids.length > 0)
          .map(([term, ids]) => (
            <div key={term} className="contents">
              <dt className="text-muted-foreground">
                {term} ({ids.length})
              </dt>
              <dd className="min-w-0 font-mono break-all">{ids.join(", ")}</dd>
            </div>
          ))
      )}
    </dl>
  );
}
