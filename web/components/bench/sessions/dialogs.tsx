"use client";

import { LoaderCircle, Save, Trash2 } from "lucide-react";
import { useState, type ComponentProps } from "react";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import type { Session } from "../api";
import { BENCH } from "../dictionary";
import { DESCRIPTION_CHARS } from "./listing";
import { NAME_CHARS } from "./naming";
import { NewSessionForm } from "./new-session-form";

const W = BENCH.sessions;

type Open = { open: boolean; onOpenChange: (open: boolean) => void };

/** « New session »: the form in a dialog. */
export function NewSessionDialog({ open, onOpenChange, ...form }: Open & ComponentProps<typeof NewSessionForm>) {
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent closeLabel={W.close} className="max-h-[90dvh] overflow-y-auto sm:max-w-2xl">
        <DialogHeader>
          <DialogTitle>{W.launch.title}</DialogTitle>
          <DialogDescription>{W.launch.description}</DialogDescription>
        </DialogHeader>
        <NewSessionForm {...form} />
      </DialogContent>
    </Dialog>
  );
}

/** A session renamed or described from its row: the name normalised by the API, the description free. */
export function DescribeDialog({
  session,
  pending,
  error,
  onOpenChange,
  onSave,
}: {
  session: Session;
  pending: boolean;
  error: string | null;
  onOpenChange: (open: boolean) => void;
  onSave: (body: { name: string; description: string | null }) => void;
}) {
  const [name, setName] = useState(session.name);
  const [description, setDescription] = useState(session.description ?? "");
  const D = W.describeDialog;
  return (
    <Dialog open onOpenChange={onOpenChange}>
      <DialogContent closeLabel={W.close} className="sm:max-w-lg">
        <DialogHeader>
          <DialogTitle>{D.title}</DialogTitle>
          <DialogDescription>{D.description}</DialogDescription>
        </DialogHeader>
        <form
          className="space-y-3"
          onSubmit={(e) => {
            e.preventDefault();
            onSave({ name, description: description.trim() || null });
          }}
        >
          <Input aria-label={D.name} value={name} maxLength={NAME_CHARS * 2} onChange={(e) => setName(e.target.value)} className="font-mono text-xs" />
          <Textarea
            aria-label={D.descriptionLabel}
            placeholder={D.descriptionPlaceholder}
            rows={3}
            maxLength={DESCRIPTION_CHARS}
            value={description}
            onChange={(e) => setDescription(e.target.value)}
            className="text-xs"
          />
          {error && (
            <p role="alert" className="text-xs text-bad">
              {error}
            </p>
          )}
          <DialogFooter>
            <Button type="button" variant="ghost" size="sm" onClick={() => onOpenChange(false)}>
              {W.cancel}
            </Button>
            <Button type="submit" size="sm" disabled={pending || name.trim() === ""}>
              {pending ? <LoaderCircle className="animate-spin" aria-hidden /> : <Save aria-hidden />} {D.save}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}

/** A session deleted from its row, once the PO confirms: its answers and grades go with it. */
export function DeleteDialog({
  session,
  pending,
  error,
  onOpenChange,
  onConfirm,
}: {
  session: Session;
  pending: boolean;
  error: string | null;
  onOpenChange: (open: boolean) => void;
  onConfirm: () => void;
}) {
  const D = W.deleteDialog;
  return (
    <Dialog open onOpenChange={onOpenChange}>
      <DialogContent closeLabel={W.close} className="sm:max-w-md">
        <DialogHeader>
          <DialogTitle>{D.title(session.name)}</DialogTitle>
          <DialogDescription>{D.description}</DialogDescription>
        </DialogHeader>
        {error && (
          <p role="alert" className="text-xs text-bad">
            {error}
          </p>
        )}
        <DialogFooter>
          <Button variant="ghost" size="sm" onClick={() => onOpenChange(false)}>
            {W.cancel}
          </Button>
          <Button variant="destructive" size="sm" disabled={pending} onClick={onConfirm}>
            {pending ? <LoaderCircle className="animate-spin" aria-hidden /> : <Trash2 aria-hidden />} {D.confirm}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
