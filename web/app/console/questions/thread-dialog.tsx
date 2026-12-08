"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { LoaderCircle, MessagesSquare } from "lucide-react";
import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { THREAD_ID, type ThreadSetMade } from "./api";
import { benchApi } from "./bench-api";

/*
 * « New set ▾ → From a conversation » (TC.31, ADR-093): the PO pastes the id of one of René's threads (the chat's header
 * shows it), and the API reads that thread, no model call, into a question set: the PO's messages in order become the
 * questions, René's answers there the recording that René A shows in every session on the set, never asked again. René
 * B then replays the questions in one conversation on the model the PO picks. This dialog only checks the id's shape
 * and shows what the API refused (an unknown thread, one still running, one with no message).
 */

export function ThreadDialog({
  open,
  onOpenChange,
  onMade,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  /** The set is written: the page opens it in the workbench. */
  onMade: (made: ThreadSetMade) => void;
}) {
  const queryClient = useQueryClient();
  const [value, setValue] = useState("");
  const threadId = value.trim();
  const shaped = THREAD_ID.test(threadId);

  const make = useMutation({
    mutationFn: () => benchApi.fromThread(threadId),
    onSuccess: async (made) => {
      await queryClient.invalidateQueries({ queryKey: ["question-sets", "sets"] });
      setValue("");
      onMade(made);
    },
  });

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent closeLabel="Close" className="sm:max-w-xl">
        <DialogHeader>
          <DialogTitle>A set from a conversation</DialogTitle>
          <DialogDescription>
            Paste the id of one of René&apos;s threads, as the chat&apos;s header shows it. Its messages, in order, become the
            set&apos;s questions, each with the screen it was sent from; René&apos;s answers there are kept as René A, never asked
            again. Choose René B&apos;s model, then « Launch all » replays the questions in one conversation. Code reads the
            thread: no model is called.
          </DialogDescription>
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
            aria-label="Chat thread id"
            aria-invalid={(threadId !== "" && !shaped) || make.isError || undefined}
            placeholder="chat-30bd8410804d4e71a76ea42210b81965"
            className="font-mono text-xs"
          />
          {threadId !== "" && !shaped && (
            <p className="text-xs text-muted-foreground">A thread id reads chat- then 32 hex digits.</p>
          )}
          {make.error && (
            <p role="alert" className="text-xs text-bad">
              Not taken: {make.error.message}
            </p>
          )}
          <DialogFooter>
            <Button type="button" variant="outline" onClick={() => onOpenChange(false)}>
              Cancel
            </Button>
            <Button type="submit" disabled={!shaped || make.isPending}>
              {make.isPending ? <LoaderCircle className="animate-spin" aria-hidden /> : <MessagesSquare aria-hidden />} Make set
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}
