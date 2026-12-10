"use client";

import { FileUp, LoaderCircle, Upload } from "lucide-react";
import { useRef, useState } from "react";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Textarea } from "@/components/ui/textarea";
import { BENCH } from "../dictionary";
import { IMPORT_BYTES } from "./api";

const W = BENCH.sets.importing;
const KB = IMPORT_BYTES / 1024;
const bytes = (text: string) => new TextEncoder().encode(text).length;

/**
 * « Import set » (TC.25): a set file's YAML, pasted or picked (read here, in the browser), sent as is. The API checks it
 * against the set model and writes it as a new set with its own id; this dialog only reads the file and shows what
 * the API refused (`error`).
 */
export function ImportDialog({
  open,
  onOpenChange,
  pending,
  error,
  onImport,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  pending: boolean;
  error: string | null;
  onImport: (text: string) => void;
}) {
  const fileInput = useRef<HTMLInputElement>(null);
  const [text, setText] = useState("");
  const [fileName, setFileName] = useState<string | null>(null);
  const [fileError, setFileError] = useState<string | null>(null);
  const size = bytes(text);
  const tooLarge = size > IMPORT_BYTES;

  const pick = async (file: File | undefined) => {
    setFileError(null);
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
          }}
          spellCheck={false}
          aria-label={W.yaml}
          aria-invalid={tooLarge || error !== null || undefined}
          placeholder={W.placeholder}
          className="field-sizing-fixed h-72 resize-y font-mono text-xs"
        />
        {fileError && <p className="text-xs text-bad">{fileError}</p>}
        {error && (
          <div role="alert" className="space-y-1 text-xs text-bad">
            <p>{W.refused}</p>
            <pre className="max-h-40 overflow-auto font-mono whitespace-pre-wrap">{error}</pre>
          </div>
        )}
        <DialogFooter>
          <Button variant="outline" onClick={() => onOpenChange(false)}>
            {BENCH.sets.cancel}
          </Button>
          <Button disabled={text.trim() === "" || tooLarge || pending} onClick={() => onImport(text)}>
            {pending ? <LoaderCircle className="animate-spin" aria-hidden /> : <Upload aria-hidden />} {W.submit}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
