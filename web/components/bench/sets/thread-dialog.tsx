"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Eye, LoaderCircle, MessagesSquare } from "lucide-react";
import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { BENCH } from "../dictionary";
import { useTarget } from "../target";
import { SETS_KEY, setsApi, THREAD_ID, TITLE_CHARS, type Folder, type ThreadSetMade } from "./api";
import { FolderSelect } from "./folders";

/*
 * « New set ▾ → From a conversation » (TC.31, ADR-093, ADR-120; round 4: preview, name, folder): the PO pastes the id
 * of one of the target's threads (the chat's header shows it) and previews it: the API reads that thread, no model
 * call and nothing written, into the set it makes (the PO's messages in order become the questions, the answers given
 * there its recorded session). The PO names it (the thread's title by default), picks its folder, and creates it: the
 * set and its recorded session are written. This dialog only checks the id's shape and shows what the API refused
 * (an unknown thread, one still running, one with no message).
 */

const W = BENCH.sets.thread;

export function ThreadDialog({
  open,
  onOpenChange,
  folders,
  onMade,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  folders: Folder[];
  /** The set and its recorded session are written: the page opens them in the workbench. */
  onMade: (made: ThreadSetMade) => void;
}) {
  const queryClient = useQueryClient();
  const { name } = useTarget();
  const [value, setValue] = useState("");
  const [title, setTitle] = useState("");
  const [folder, setFolder] = useState<string | null>(null);
  const threadId = value.trim();
  const shaped = THREAD_ID.test(threadId);

  const preview = useMutation({
    mutationFn: () => setsApi.previewThread(threadId),
    onSuccess: (shown) => setTitle(shown.set.title ?? ""),
  });
  const make = useMutation({
    mutationFn: () => setsApi.fromThread(threadId, title.trim() || null, folder),
    onSuccess: async (made) => {
      await queryClient.invalidateQueries({ queryKey: SETS_KEY });
      await queryClient.invalidateQueries({ queryKey: ["bench", "sessions"] });
      setValue("");
      preview.reset();
      onMade(made);
    },
  });
  const shown = preview.data;
  const error = preview.error ?? make.error;

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent closeLabel={BENCH.sets.close} className="max-h-[88dvh] overflow-y-auto sm:max-w-2xl">
        <DialogHeader>
          <DialogTitle>{W.title}</DialogTitle>
          <DialogDescription>{W.description(name)}</DialogDescription>
        </DialogHeader>

        <form
          className="flex gap-2"
          onSubmit={(e) => {
            e.preventDefault();
            if (shaped && !preview.isPending) preview.mutate();
          }}
        >
          <Input
            value={value}
            onChange={(e) => {
              setValue(e.target.value);
              preview.reset();
              make.reset();
            }}
            spellCheck={false}
            autoComplete="off"
            aria-label={W.label}
            aria-invalid={(threadId !== "" && !shaped) || preview.isError || undefined}
            placeholder={W.placeholder}
            className="font-mono text-xs"
          />
          <Button type="submit" variant="outline" disabled={!shaped || preview.isPending}>
            {preview.isPending ? <LoaderCircle className="animate-spin" aria-hidden /> : <Eye aria-hidden />} {W.preview}
          </Button>
        </form>
        {threadId !== "" && !shaped && <p className="text-xs text-muted-foreground">{W.shape}</p>}

        {shown && (
          <div className="space-y-3">
            <p className="text-[11px] tracking-wide text-muted-foreground uppercase">{W.questions(shown.set.questions.length)}</p>
            <ol className="scroll-thin max-h-64 space-y-1 overflow-y-auto rounded-lg border p-2 text-xs">
              {shown.set.questions.map((q) => {
                const recorded = q.recorded as { status?: string } | null | undefined;
                return (
                  <li key={q.id} className="flex gap-2">
                    <span className="shrink-0 font-mono text-muted-foreground">{q.id}</span>
                    <span lang="fr" className="min-w-0 flex-1">
                      {q.text}
                    </span>
                    <span className="shrink-0 text-[11px] text-muted-foreground">
                      {recorded?.status === "done" ? W.answered : W.notAnswered(recorded?.status ?? "—")}
                    </span>
                  </li>
                );
              })}
            </ol>
            {shown.notes.map((note) => (
              <p key={note} className="text-xs text-warn">
                {note}
              </p>
            ))}
            <div className="grid gap-3 sm:grid-cols-[minmax(0,1fr)_auto]">
              <label className="space-y-1 text-xs text-muted-foreground">
                {W.name}
                <Input
                  lang="fr"
                  value={title}
                  maxLength={TITLE_CHARS}
                  placeholder={W.namePlaceholder}
                  onChange={(e) => setTitle(e.target.value)}
                  className="h-8 text-sm text-foreground"
                />
              </label>
              <div className="space-y-1 text-xs text-muted-foreground">
                {BENCH.sets.folders.pick}
                <FolderSelect folders={folders} value={folder} onChange={setFolder} />
              </div>
            </div>
          </div>
        )}

        {error && (
          <p role="alert" className="text-xs text-bad">
            {W.refused(error.message)}
          </p>
        )}
        <DialogFooter>
          <Button type="button" variant="outline" onClick={() => onOpenChange(false)}>
            {BENCH.sets.cancel}
          </Button>
          <Button disabled={!shown || make.isPending} onClick={() => make.mutate()}>
            {make.isPending ? <LoaderCircle className="animate-spin" aria-hidden /> : <MessagesSquare aria-hidden />} {W.submit}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
