"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { FileUp, LoaderCircle, MessagesSquare, Upload } from "lucide-react";
import { useRef, useState } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { useCanAct } from "@/app/console/_components/can-act";
import { READ_ONLY_TITLE } from "@/lib/account";
import { BENCH } from "../dictionary";
import { ActionHint } from "../action-hint";
import { useTarget } from "../target";
import { IMPORT_BYTES, SETS_KEY, setsApi, THREAD_ID, type Draft } from "./api";
import { DRAFT_KEY } from "./set-editor";

/*
 * Two of the sets panel's views that make a draft (owner, round 6: « generate, paste or import make a draft the PO
 * edits, then Save set »). Import: a set file's YAML, pasted or picked (read here, in the browser), checked by the API
 * against the set model and held as a draft with its own id (`POST /drafts/import`). From a conversation: the id of one
 * of the target's threads, read by code into a draft (`POST /drafts/conversation`: the PO's messages in order become
 * the questions; no model call). Neither writes a set nor starts a session: the draft view does the rest.
 */

const KB = IMPORT_BYTES / 1024;
const bytes = (text: string) => new TextEncoder().encode(text).length;

/** The draft made: held in the query cache so the draft view reads it at once. */
function useDraftMade(onDraft: (id: string) => void) {
  const queryClient = useQueryClient();
  return (draft: Draft) => {
    queryClient.setQueryData(DRAFT_KEY(draft.id), draft);
    void queryClient.invalidateQueries({ queryKey: [...SETS_KEY, "drafts"], exact: true });
    onDraft(draft.id);
  };
}

export function ImportView({ onDraft }: { onDraft: (draftId: string) => void }) {
  const W = BENCH.sets.importing;
  const canAct = useCanAct();
  const made = useDraftMade(onDraft);
  const fileInput = useRef<HTMLInputElement>(null);
  const [text, setText] = useState("");
  const [fileName, setFileName] = useState<string | null>(null);
  const [fileError, setFileError] = useState<string | null>(null);
  const size = bytes(text);
  const tooLarge = size > IMPORT_BYTES;
  const send = useMutation({ mutationFn: () => setsApi.importDraft(text), onSuccess: made });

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
    <div className="space-y-3">
      <p className="text-xs text-muted-foreground">{W.description(KB)}</p>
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
        className="field-sizing-fixed h-80 resize-y font-mono text-xs"
      />
      {fileError && <p className="text-xs text-bad">{fileError}</p>}
      {send.error && (
        <div role="alert" className="space-y-1 text-xs text-bad">
          <p>{W.refused}</p>
          <pre className="max-h-40 overflow-auto font-mono whitespace-pre-wrap">{send.error.message}</pre>
        </div>
      )}
      <div className="flex justify-end">
        <ActionHint hint={!canAct ? READ_ONLY_TITLE : undefined} wrap>
          <Button disabled={!canAct || text.trim() === "" || tooLarge || send.isPending} onClick={() => send.mutate()}>
            {send.isPending ? <LoaderCircle className="animate-spin" aria-hidden /> : <Upload aria-hidden />} {send.isPending ? W.reading : W.submit}
          </Button>
        </ActionHint>
      </div>
    </div>
  );
}

export function ConversationView({ onDraft }: { onDraft: (draftId: string) => void }) {
  const W = BENCH.sets.thread;
  const canAct = useCanAct();
  const { name } = useTarget();
  const made = useDraftMade(onDraft);
  const [value, setValue] = useState("");
  const threadId = value.trim();
  const shaped = THREAD_ID.test(threadId);
  const read = useMutation({ mutationFn: () => setsApi.conversationDraft(threadId), onSuccess: made });
  return (
    <div className="space-y-3">
      <p className="text-xs text-muted-foreground">{W.description(name)}</p>
      <form
        className="flex gap-2"
        onSubmit={(e) => {
          e.preventDefault();
          if (canAct && shaped && !read.isPending) read.mutate();
        }}
      >
        <Input
          value={value}
          onChange={(e) => {
            setValue(e.target.value);
            read.reset();
          }}
          spellCheck={false}
          autoComplete="off"
          aria-label={W.label}
          aria-invalid={(threadId !== "" && !shaped) || read.isError || undefined}
          placeholder={W.placeholder}
          className="font-mono text-xs"
        />
        <ActionHint hint={!canAct ? READ_ONLY_TITLE : undefined} wrap>
          <Button type="submit" disabled={!canAct || !shaped || read.isPending}>
            {read.isPending ? <LoaderCircle className="animate-spin" aria-hidden /> : <MessagesSquare aria-hidden />}
            {read.isPending ? W.reading : W.submit}
          </Button>
        </ActionHint>
      </form>
      {threadId !== "" && !shaped && <p className="text-xs text-muted-foreground">{W.shape}</p>}
      {read.error && (
        <p role="alert" className="text-xs text-bad">
          {W.refused(read.error.message)}
        </p>
      )}
    </div>
  );
}
