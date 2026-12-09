"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { FileUp, LoaderCircle, Upload } from "lucide-react";
import { useRef, useState } from "react";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Textarea } from "@/components/ui/textarea";
import { IMPORT_BYTES, questionSetsApi, type Imported } from "./api";

/*
 * « New set ▾ → Import set » (TC.25, ADR-083): a set file's YAML, pasted or picked (read here, in the browser), sent
 * to `POST /console/question-sets/sets/import`. The API checks it against the set model and writes it as a new set
 * (its own id, `provider: imported`); this dialog only reads the file and shows what the API refused.
 */

const KB = IMPORT_BYTES / 1024;
const bytes = (text: string) => new TextEncoder().encode(text).length;

export function ImportDialog({
  open,
  onOpenChange,
  onImported,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  /** The set is written: the page opens it in the workbench. */
  onImported: (imported: Imported) => void;
}) {
  const queryClient = useQueryClient();
  const fileInput = useRef<HTMLInputElement>(null);
  const [text, setText] = useState("");
  const [fileName, setFileName] = useState<string | null>(null);
  const [fileError, setFileError] = useState<string | null>(null);
  const size = bytes(text);
  const tooLarge = size > IMPORT_BYTES;

  const send = useMutation({
    mutationFn: () => questionSetsApi.importSet(text),
    onSuccess: async (imported) => {
      await queryClient.invalidateQueries({ queryKey: ["question-sets", "sets"] });
      setText("");
      setFileName(null);
      onImported(imported);
    },
  });

  const pick = async (file: File | undefined) => {
    setFileError(null);
    send.reset();
    if (!file) return;
    if (file.size > IMPORT_BYTES) {
      setFileError(`${file.name} is over ${KB} KB: not read.`);
      return;
    }
    setFileName(file.name);
    setText(await file.text());
  };

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent closeLabel="Close" className="sm:max-w-2xl">
        <DialogHeader>
          <DialogTitle>Import a question set</DialogTitle>
          <DialogDescription>
            Paste a set file&apos;s YAML or pick a <code className="font-mono">.yaml</code> /{" "}
            <code className="font-mono">.yml</code> file (at most {KB} KB): a set as the workbench serves it, or one of{" "}
            <code className="font-mono">evals/assistant/sets/</code>. It becomes a new set with its own id: no set is
            overwritten. Its expected figures and cites are kept as the file wrote them, not recomputed on today&apos;s
            data. A golden set imports as an ordinary, editable one: golden sets stay the lead&apos;s.
          </DialogDescription>
        </DialogHeader>

        <div className="flex flex-wrap items-center gap-2">
          <input
            ref={fileInput}
            type="file"
            accept=".yaml,.yml,application/yaml,application/x-yaml,text/yaml"
            className="sr-only"
            tabIndex={-1}
            aria-hidden
            onChange={(e) => {
              void pick(e.target.files?.[0]);
              e.target.value = ""; // the same file picked again is read again
            }}
          />
          <Button type="button" size="sm" variant="outline" onClick={() => fileInput.current?.click()}>
            <FileUp aria-hidden /> Choose file
          </Button>
          <span className="truncate font-mono text-xs text-muted-foreground">{fileName ?? "or paste below"}</span>
          <span className={tooLarge ? "ml-auto text-xs text-bad tabular-nums" : "ml-auto text-xs text-muted-foreground tabular-nums"}>
            {(size / 1024).toFixed(1)} / {KB} KB
          </span>
        </div>

        <Textarea
          value={text}
          onChange={(e) => {
            setText(e.target.value);
            setFileName(null);
            send.reset();
          }}
          spellCheck={false}
          aria-label="Question set YAML"
          aria-invalid={tooLarge || send.isError || undefined}
          placeholder={"set: qs-…\ntitle: …\nsettings: …\nquestions:\n- id: q01\n  …"}
          className="field-sizing-fixed h-72 resize-y font-mono text-xs"
        />

        {fileError && <p className="text-xs text-bad">{fileError}</p>}
        {send.error && (
          <div role="alert" className="space-y-1 text-xs text-bad">
            <p>Not imported:</p>
            <pre className="max-h-40 overflow-auto font-mono whitespace-pre-wrap">{send.error.message}</pre>
          </div>
        )}

        <DialogFooter>
          <Button variant="outline" onClick={() => onOpenChange(false)}>
            Cancel
          </Button>
          <Button disabled={text.trim() === "" || tooLarge || send.isPending} onClick={() => send.mutate()}>
            {send.isPending ? <LoaderCircle className="animate-spin" aria-hidden /> : <Upload aria-hidden />} Import set
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
