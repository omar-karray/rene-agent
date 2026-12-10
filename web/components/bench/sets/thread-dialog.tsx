"use client";

import { LoaderCircle, MessagesSquare } from "lucide-react";
import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { BENCH } from "../dictionary";
import { THREAD_ID } from "./api";

const W = BENCH.sets.thread;

/**
 * « From a conversation » (TC.31, ADR-120): the PO pastes a chat thread's id; the API reads the thread (no model call)
 * into a set and a recorded session holding the thread's own answers, on its model. This dialog only checks the id's
 * shape and shows what the API refused (an unknown thread, one still running, one with no message).
 */
export function ThreadDialog({
  open,
  onOpenChange,
  pending,
  error,
  onMake,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  pending: boolean;
  error: string | null;
  onMake: (threadId: string) => void;
}) {
  const [value, setValue] = useState("");
  const threadId = value.trim();
  const shaped = THREAD_ID.test(threadId);
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent closeLabel={BENCH.sets.close} className="sm:max-w-xl">
        <DialogHeader>
          <DialogTitle>{W.title}</DialogTitle>
          <DialogDescription>{W.description}</DialogDescription>
        </DialogHeader>
        <form
          className="space-y-2"
          onSubmit={(e) => {
            e.preventDefault();
            if (shaped && !pending) onMake(threadId);
          }}
        >
          <Input
            value={value}
            onChange={(e) => setValue(e.target.value)}
            spellCheck={false}
            autoComplete="off"
            aria-label={W.label}
            aria-invalid={(threadId !== "" && !shaped) || error !== null || undefined}
            placeholder={W.placeholder}
            className="font-mono text-xs"
          />
          {threadId !== "" && !shaped && <p className="text-xs text-muted-foreground">{W.shape}</p>}
          {error && (
            <p role="alert" className="text-xs text-bad">
              {W.refused(error)}
            </p>
          )}
          <DialogFooter>
            <Button type="button" variant="outline" onClick={() => onOpenChange(false)}>
              {BENCH.sets.cancel}
            </Button>
            <Button type="submit" disabled={!shaped || pending}>
              {pending ? <LoaderCircle className="animate-spin" aria-hidden /> : <MessagesSquare aria-hidden />} {W.submit}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}
