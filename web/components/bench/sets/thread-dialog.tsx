"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { LoaderCircle, MessagesSquare } from "lucide-react";
import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { BENCH } from "../dictionary";
import { useTarget } from "../target";
import { SETS_KEY, setsApi, THREAD_ID, type ThreadSetMade } from "./api";

/*
 * « New set ▾ → From a conversation » (TC.31, ADR-093, ADR-120): the PO pastes the id of one of the target's threads
 * (the chat's header shows it), and the API reads that thread, no model call, into a question set: the PO's messages in
 * order become the questions, the answers given there its recorded session (the thread's model, never asked again).
 * A new session in conversation mode then replays the questions. This dialog only checks the id's shape and shows what
 * the API refused (an unknown thread, one still running, one with no message).
 */

const W = BENCH.sets.thread;

export function ThreadDialog({
  open,
  onOpenChange,
  onMade,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  /** The set and its recorded session are written: the page opens them in the workbench. */
  onMade: (made: ThreadSetMade) => void;
}) {
  const queryClient = useQueryClient();
  const { name } = useTarget();
  const [value, setValue] = useState("");
  const threadId = value.trim();
  const shaped = THREAD_ID.test(threadId);

  const make = useMutation({
    mutationFn: () => setsApi.fromThread(threadId),
    onSuccess: async (made) => {
      await queryClient.invalidateQueries({ queryKey: [...SETS_KEY, "sets"] });
      await queryClient.invalidateQueries({ queryKey: ["bench", "sessions"] });
      setValue("");
      onMade(made);
    },
  });

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent closeLabel={BENCH.sets.close} className="sm:max-w-xl">
        <DialogHeader>
          <DialogTitle>{W.title}</DialogTitle>
          <DialogDescription>{W.description(name)}</DialogDescription>
        </DialogHeader>

        <form
          className="space-y-2"
          onSubmit={(e) => {
            e.preventDefault();
            if (shaped && !make.isPending) make.mutate();
          }}
        >
          <Input
            value={value}
            onChange={(e) => {
              setValue(e.target.value);
              make.reset();
            }}
            spellCheck={false}
            autoComplete="off"
            aria-label={W.label}
            aria-invalid={(threadId !== "" && !shaped) || make.isError || undefined}
            placeholder={W.placeholder}
            className="font-mono text-xs"
          />
          {threadId !== "" && !shaped && <p className="text-xs text-muted-foreground">{W.shape}</p>}
          {make.error && (
            <p role="alert" className="text-xs text-bad">
              {W.refused(make.error.message)}
            </p>
          )}
          <DialogFooter>
            <Button type="button" variant="outline" onClick={() => onOpenChange(false)}>
              {BENCH.sets.cancel}
            </Button>
            <Button type="submit" disabled={!shaped || make.isPending}>
              {make.isPending ? <LoaderCircle className="animate-spin" aria-hidden /> : <MessagesSquare aria-hidden />} {W.submit}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}
