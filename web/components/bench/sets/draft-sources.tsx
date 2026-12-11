"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useRef, useState } from "react";
import { Button } from "@/components/ui/button";
import { Field, INPUT, TEXTAREA } from "@/components/kit/console/fields";
import { ModalFrame, type ModalSecondary } from "@/components/kit/console/modal";
import { cn } from "@/lib/utils";
import { BENCH } from "../dictionary";
import { useTarget } from "../target";
import { IMPORT_BYTES, SETS_KEY, setsApi, THREAD_ID, type Draft } from "./api";
import { DRAFT_KEY } from "./set-editor";

/*
 * Two of the sets dialog's views that make a draft (round 6: « generate, paste or import make a draft the PO edits,
 * then Save set »; round 7: the console's modal standard, one primary per step). Import: a set file's YAML, pasted or
 * picked (read here, in the browser), checked by the API against the set model and held as a draft with its own id
 * (`POST /drafts/import`). From a conversation: the id of one of the target's threads, read by code into a draft
 * (`POST /drafts/conversation`: the PO's messages in order become the questions; no model call). Neither writes a
 * set: the draft view, next, does.
 */

const KB = IMPORT_BYTES / 1024;
const bytes = (text: string) => new TextEncoder().encode(text).length;
const V = BENCH.sets.views;

/** The draft made: held in the query cache so the draft view reads it at once. */
function useDraftMade(onDraft: (id: string) => void) {
  const queryClient = useQueryClient();
  return (draft: Draft) => {
    queryClient.setQueryData(DRAFT_KEY(draft.id), draft);
    void queryClient.invalidateQueries({ queryKey: [...SETS_KEY, "drafts"], exact: true });
    onDraft(draft.id);
  };
}

type ViewProps = { onDraft: (draftId: string) => void; secondary?: ModalSecondary; onClose: () => void };

export function ImportView({ onDraft, secondary, onClose }: ViewProps) {
  const W = BENCH.sets.importing;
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
    <ModalFrame
      title={V.import}
      lead={V.importLead}
      onClose={onClose}
      secondary={secondary}
      error={send.error}
      primary={{
        label: W.submit,
        pendingLabel: W.reading,
        pending: send.isPending,
        blocked: text.trim() === "" ? W.empty : tooLarge ? W.tooLarge(fileName ?? W.yaml, KB) : null,
        onSubmit: () => send.mutate(),
      }}
    >
      <div className="space-y-3">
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
            {W.choose}
          </Button>
          <span className="truncate font-mono text-xs text-muted-foreground">{fileName ?? W.orPaste}</span>
          <span className={cn("ml-auto text-xs tabular-nums", tooLarge ? "text-bad" : "text-muted-foreground")}>{W.size(size / 1024, KB)}</span>
        </div>
        <Field label={W.yaml} hint={W.description(KB)} error={fileError}>
          {(control) => (
            <textarea
              {...control}
              value={text}
              onChange={(e) => {
                setText(e.target.value);
                setFileName(null);
                send.reset();
              }}
              spellCheck={false}
              aria-invalid={tooLarge || send.isError || control["aria-invalid"] || undefined}
              placeholder={W.placeholder}
              data-autofocus
              className={cn(TEXTAREA, "h-72 resize-y field-sizing-fixed")}
            />
          )}
        </Field>
      </div>
    </ModalFrame>
  );
}

export function ConversationView({ onDraft, secondary, onClose }: ViewProps) {
  const W = BENCH.sets.thread;
  const { name } = useTarget();
  const made = useDraftMade(onDraft);
  const [value, setValue] = useState("");
  const threadId = value.trim();
  const shaped = THREAD_ID.test(threadId);
  const read = useMutation({ mutationFn: () => setsApi.conversationDraft(threadId), onSuccess: made });
  return (
    <ModalFrame
      title={V.conversation}
      lead={V.conversationLead(name)}
      onClose={onClose}
      secondary={secondary}
      error={read.error}
      primary={{
        label: W.submit,
        pendingLabel: W.reading,
        pending: read.isPending,
        blocked: threadId === "" ? W.empty : shaped ? null : W.shape,
        onSubmit: () => read.mutate(),
      }}
    >
      <Field label={W.label} hint={W.description(name)} error={threadId !== "" && !shaped ? W.shape : null}>
        {(control) => (
          <input
            {...control}
            value={value}
            onChange={(e) => {
              setValue(e.target.value);
              read.reset();
            }}
            spellCheck={false}
            autoComplete="off"
            placeholder={W.placeholder}
            className={cn(INPUT, "w-full font-mono text-xs md:text-xs")}
          />
        )}
      </Field>
    </ModalFrame>
  );
}
