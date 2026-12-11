"use client";

import { useMutation } from "@tanstack/react-query";
import { useRef, useState } from "react";
import { useCanAct } from "@/app/console/_components/can-act";
import { Button } from "@/components/ui/button";
import { llmApi, type ModelFileImport } from "./api";
import { TEXTAREA } from "./fields";
import { ErrorLine, useRefreshCatalog, WriteButton } from "./parts";
import { MODEL_FILE as W } from "./words";

/*
 * The model file (ADR-121, `kit/llm/model_file.py`): the catalog as YAML, to carry it from one stack to another, in
 * « Add models »'s « Type it » tab. « Export » downloads `models.yaml` (providers and models, never a key: a console key
 * stays sealed where it was set); « Import file » sends a file back, an upsert that never deletes, and says what it
 * added and changed. Both are quiet buttons: the modal's one primary stays « Add N models ».
 */

const MAX_BYTES = 256_000; // the API's bound

export function ModelFile() {
  const canAct = useCanAct();
  const refresh = useRefreshCatalog();
  const [yaml, setYaml] = useState("");
  const [fileName, setFileName] = useState("");
  const picker = useRef<HTMLInputElement>(null);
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
    <div className="space-y-3 text-xs">
      <div className="flex flex-wrap items-center gap-2">
        <Button type="button" size="sm" variant="outline" onClick={() => download.mutate()} disabled={download.isPending}>
          {download.isPending ? W.exporting : W.export}
        </Button>
        <span className="text-muted-foreground">{W.exportHint}</span>
      </div>
      <ErrorLine error={download.error} />
      <div className="flex flex-col gap-1.5">
        <span className="font-medium">{W.import}</span>
        {/* the browser's own file control speaks the browser's language: a button of the kit's words instead */}
        <div className="flex flex-wrap items-center gap-2">
          <Button type="button" size="sm" variant="outline" onClick={() => picker.current?.click()}>
            {W.choose}
          </Button>
          <span className="text-muted-foreground">{fileName || W.noFile}</span>
        </div>
        <input
          ref={picker}
          type="file"
          accept=".yaml,.yml,application/yaml,text/yaml"
          className="sr-only"
          tabIndex={-1}
          aria-label={W.import}
          onChange={async (e) => {
            const file = e.target.files?.[0];
            upload.reset();
            setFileName(file?.name ?? "");
            setYaml(file ? await file.text() : "");
          }}
        />
      </div>
      <textarea
        value={yaml}
        onChange={(e) => setYaml(e.target.value)}
        placeholder={W.paste}
        aria-label={W.paste}
        spellCheck={false}
        className={`${TEXTAREA} max-h-60 w-full`}
      />
      <div className="flex flex-wrap items-center gap-2">
        <WriteButton
          canAct={canAct}
          type="button"
          disabled={yaml.trim() === "" || tooBig || upload.isPending}
          onClick={() => upload.mutate()}
        >
          {upload.isPending ? W.running : W.run}
        </WriteButton>
        <span className="text-muted-foreground">{tooBig ? W.tooBig : W.hint}</span>
      </div>
      <ErrorLine error={upload.error} />
      {upload.data && <ImportSummary summary={upload.data} />}
    </div>
  );
}

function ImportSummary({ summary: s }: { summary: ModelFileImport }) {
  const lines: [string, string[]][] = [
    [W.lines.providersAdded, s.providers_added],
    [W.lines.providersUpdated, s.providers_updated],
    [W.lines.providersSkipped, s.providers_skipped],
    [W.lines.modelsAdded, s.models_added],
    [W.lines.modelsUpdated, s.models_updated],
  ];
  const empty = lines.every(([, ids]) => ids.length === 0);
  return (
    <dl className="grid grid-cols-[11rem_1fr] gap-x-3 gap-y-1" aria-live="polite">
      {empty ? (
        <dd className="col-span-2 text-muted-foreground">{W.nothing}</dd>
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
