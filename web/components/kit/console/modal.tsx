"use client";

import type { FormEvent, KeyboardEvent, ReactNode } from "react";
import { useCanAct } from "@/app/console/_components/can-act";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { READ_ONLY_TITLE } from "@/lib/account";
import { cn } from "@/lib/utils";
import { COMMON } from "./words";

/*
 * The console's one modal (ADR-121; owner, 2026-12-11: « all of it in a modal », René's product modals the baseline):
 * a title, a one-line lead, a body that scrolls while the header and the footer stay, and a footer with the reason the
 * action waits (a line, never a tooltip only) or its error on the left, then a quiet « Cancel » and one primary that
 * says its exact action, sized to its words (« Add 3 models », « Save provider », « Use this model »), and its pending
 * state (« Adding… »). Sizes: `sm` (a confirmation), `md` (a form), `lg` (two panes).
 *
 * Keyboard: Esc closes (Radix); Enter submits the primary when it can go (the body is a form: a text field submits on
 * its own, a checkbox or a radio row does too); focus lands on the field marked `data-autofocus`, else the first field,
 * and returns to the opener on close (Radix keeps the element focused before it opened). A reader (ADR-107) sees the
 * primary greyed with why.
 *
 * `ConsoleModal` is the shell and the frame in one. A component that owns its state inside the modal renders
 * `ModalShell` and, inside, `ModalFrame`; the render tests draw a `ModalFrame` alone (a closed portal draws nothing).
 */

export type ModalSize = "sm" | "md" | "lg";

const WIDTH: Record<ModalSize, string> = {
  sm: "sm:max-w-md",
  md: "sm:max-w-xl",
  lg: "sm:max-w-4xl h-[min(42rem,calc(100dvh-4rem))]",
};

/** The footer's one primary: its label, its pending label, why it waits (null: it can go), destructive or not. */
export type ModalPrimary = {
  label: string;
  pendingLabel?: string;
  pending?: boolean;
  /** Why it cannot go now, shown as the footer's hint line; null or absent: it can. */
  blocked?: string | null;
  destructive?: boolean;
  onSubmit: () => void;
};

/** The quiet action on the primary's left: « Cancel » by default, which closes. */
export type ModalSecondary = { label?: string; onClick?: () => void };

/** Focus on open: the element marked `data-autofocus`, else the first field, else Radix's first tabbable. */
function focusFirst(event: Event) {
  const root = event.currentTarget instanceof HTMLElement ? event.currentTarget : null;
  const target =
    root?.querySelector<HTMLElement>("[data-autofocus]") ??
    root?.querySelector<HTMLElement>("input:not([disabled]):not([type=hidden]), textarea:not([disabled]), select:not([disabled])");
  if (target) {
    event.preventDefault();
    target.focus();
  }
}

/** The modal's window: the dialog, its size, its height held for `lg` (its panes scroll, the window does not jump). */
export function ModalShell({
  open,
  onOpenChange,
  size = "md",
  children,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  size?: ModalSize;
  children: ReactNode;
}) {
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent
        closeLabel={COMMON.close}
        onOpenAutoFocus={focusFirst}
        className={cn("max-h-[calc(100dvh-4rem)] gap-0 overflow-hidden p-0", WIDTH[size])}
        data-size={size}
      >
        {children}
      </DialogContent>
    </Dialog>
  );
}

/** The modal's frame: header, body, footer, as one form. */
export function ModalFrame({
  title,
  lead,
  primary,
  secondary,
  onClose,
  error = null,
  note,
  bodyClassName,
  children,
}: {
  title: string;
  lead?: ReactNode;
  primary: ModalPrimary;
  secondary?: ModalSecondary;
  /** What « Cancel » does when `secondary` does not say. */
  onClose: () => void;
  /** The write's error, shown on the footer's left. */
  error?: Error | null;
  /** A line on the footer's left when nothing waits and nothing failed. */
  note?: ReactNode;
  bodyClassName?: string;
  children: ReactNode;
}) {
  const canAct = useCanAct();
  const blocked = canAct ? (primary.blocked ?? null) : READ_ONLY_TITLE;
  const ready = blocked === null && !primary.pending;
  const submit = () => {
    if (ready) primary.onSubmit();
  };
  const onKeyDown = (event: KeyboardEvent<HTMLFormElement>) => {
    const target = event.target;
    const choice = target instanceof HTMLInputElement && (target.type === "checkbox" || target.type === "radio");
    if (event.key === "Enter" && choice) {
      event.preventDefault();
      submit();
    }
  };
  return (
    <form
      className="flex min-h-0 flex-1 flex-col"
      aria-label={title}
      noValidate
      onKeyDown={onKeyDown}
      onSubmit={(event: FormEvent) => {
        event.preventDefault();
        submit();
      }}
    >
      <DialogHeader className="px-5 pt-5 pb-4">
        <DialogTitle>{title}</DialogTitle>
        {lead && <DialogDescription>{lead}</DialogDescription>}
      </DialogHeader>
      <div className={cn("min-h-0 flex-1 overflow-y-auto px-5 pb-5", bodyClassName)} data-modal-body>
        {children}
      </div>
      <footer className="flex flex-wrap items-center gap-x-3 gap-y-2 border-t px-5 py-3" data-modal-footer>
        <div className="min-w-0 flex-1 text-xs" aria-live="polite">
          {error ? (
            <p role="alert" className="text-bad">
              {error.message}
            </p>
          ) : blocked ? (
            <p className="text-muted-foreground" data-blocked>
              {blocked}
            </p>
          ) : (
            note
          )}
        </div>
        <Button type="button" variant="ghost" onClick={secondary?.onClick ?? onClose} disabled={primary.pending}>
          {secondary?.label ?? COMMON.cancel}
        </Button>
        <Button
          type="submit"
          variant={primary.destructive ? "destructive" : "default"}
          disabled={!ready}
          aria-busy={primary.pending || undefined}
          data-primary
        >
          {primary.pending ? (primary.pendingLabel ?? primary.label) : primary.label}
        </Button>
      </footer>
    </form>
  );
}

/** The shell and the frame in one: what most of the console's modals are. */
export function ConsoleModal({
  open,
  onOpenChange,
  size = "md",
  ...frame
}: Omit<Parameters<typeof ModalFrame>[0], "onClose"> & {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  size?: ModalSize;
}) {
  return (
    <ModalShell open={open} onOpenChange={onOpenChange} size={size}>
      <ModalFrame {...frame} onClose={() => onOpenChange(false)} />
    </ModalShell>
  );
}

/** A deletion asked in the `sm` modal: what goes, the API's refusal when it gives one, the destructive primary. */
export function ConfirmModal({
  open,
  onOpenChange,
  title,
  body,
  action,
  pendingLabel,
  pending,
  error,
  onConfirm,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  title: string;
  body: string;
  /** The primary's exact action: « Delete provider », « Remove model ». */
  action: string;
  pendingLabel: string;
  pending: boolean;
  error: Error | null;
  onConfirm: () => void;
}) {
  return (
    <ConsoleModal
      open={open}
      onOpenChange={onOpenChange}
      size="sm"
      title={title}
      lead={body}
      error={error}
      bodyClassName="hidden"
      primary={{ label: action, pendingLabel, pending, destructive: true, onSubmit: onConfirm }}
    >
      {null}
    </ConsoleModal>
  );
}
