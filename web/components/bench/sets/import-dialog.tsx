"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { FileUp, LoaderCircle, Upload } from "lucide-react";
import { useRef, useState } from "react";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Textarea } from "@/components/ui/textarea";
import { BENCH } from "../dictionary";
import { IMPORT_BYTES, SETS_KEY, setsApi, type Folder, type Imported } from "./api";
import { FolderSelect } from "./folders";

/*
 * « New set ▾ → Import set » (TC.25, ADR-083): a set file's YAML, pasted or picked (read here, in the browser), sent
 * to `POST /console/question-sets/sets/import` with the folder it lands in. The API checks it against the set model and
 * writes it as a new set (its own id, `provider: imported`); this dialog only reads the file and shows what the API
 * refused.
 */

const W = BENCH.sets.importing;
const KB = IMPORT_BYTES / 1024;
const bytes = (text: string) => new TextEncoder().encode(text).length;

export function ImportDialog({
  open,
  onOpenChange,
  folders,
  onImported,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  folders: Folder[];
  /** The set is written: the page opens it in the workbench. */
  onImported: (imported: Imported) => void;
}) {
  const queryClient = useQueryClient();
  const fileInput = useRef<HTMLInputElement>(null);
  const [text, setText] = useState("");
  const [fileName, setFileName] = useState<string | null>(null);
  const [fileError, setFileError] = useState<string | null>(null);
  const [folder, setFolder] = useState<string | null>(null);
  const size = bytes(text);
  const tooLarge = size > IMPORT_BYTES;

  const send = useMutation({
    mutationFn: () => setsApi.importSet(text, folder),
    onSuccess: async (imported) => {
      await queryClient.invalidateQueries({ queryKey: [...SETS_KEY, "sets"] });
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
      setFileError(W.tooLarge(file.name, KB));
      return;
    }
    setFileName(file.name);
    setText(await file.text());
  };

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent closeLabel={BENCH.sets.close} className="sm:max-w-2xl">
        <DialogHeader>
          <DialogTitle>{W.title}</DialogTitle>
          <DialogDescription>{W.description(KB)}</DialogDescription>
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
            <FileUp aria-hidden /> {W.choose}
          </Button>
          <span className="truncate font-mono text-xs text-muted-foreground">{fileName ?? W.orPaste}</span>
          <span className={tooLarge ? "ml-auto text-xs text-bad tabular-nums" : "ml-auto text-xs text-muted-foreground tabular-nums"}>
            {W.size(size / 1024, KB)}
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
          aria-label={W.yaml}
          aria-invalid={tooLarge || send.isError || undefined}
          placeholder={W.placeholder}
          className="field-sizing-fixed h-72 resize-y font-mono text-xs"
        />

        {fileError && <p className="text-xs text-bad">{fileError}</p>}
        {send.error && (
          <div role="alert" className="space-y-1 text-xs text-bad">
            <p>{W.refused}</p>
            <pre className="max-h-40 overflow-auto font-mono whitespace-pre-wrap">{send.error.message}</pre>
          </div>
        )}

        <DialogFooter className="sm:items-center">
          <span className="mr-auto flex items-center gap-2 text-xs text-muted-foreground">
            {BENCH.sets.folders.pick}
            <FolderSelect folders={folders} value={folder} onChange={setFolder} />
          </span>
          <Button variant="outline" onClick={() => onOpenChange(false)}>
            {BENCH.sets.cancel}
          </Button>
          <Button disabled={text.trim() === "" || tooLarge || send.isPending} onClick={() => send.mutate()}>
            {send.isPending ? <LoaderCircle className="animate-spin" aria-hidden /> : <Upload aria-hidden />} {W.submit}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
