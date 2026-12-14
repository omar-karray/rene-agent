"use client";

import { useQuery } from "@tanstack/react-query";
import { Eraser, LoaderCircle } from "lucide-react";
import { useState } from "react";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { RadioGroup, RadioGroupItem } from "@/components/ui/radio-group";
import { cn } from "@/lib/utils";
import { api, type ResetChoice, type ResetLine, type ResetScope } from "../_lib/api";

/**
 * The confirmation of « Reset analysis » (TC.9, ADR-049): the scope, then what it clears and keeps, counted by the API
 * now (`GET /console/reset`, which changes nothing). The reset itself starts only from the button here.
 *
 * What the PO shaped on their pages (renamed, merged, moved, placed, set aside, out of the analysis, ADR-065) is kept by
 * default: the box « Also forget the PO's decisions », off unless ticked, clears it too.
 */
const SCOPES: readonly { id: ResetScope; label: string; blurb: string }[] = [
  {
    id: "grouping",
    label: "From grouping",
    blurb: "Keep René's readings of each feedback and their vectors: the next Analysis groups them again without reading.",
  },
  {
    id: "reading",
    label: "From reading",
    blurb: "Clear the readings too: the next Analysis reads every feedback again, one model call each.",
  },
];

function Lines({ title, lines, tone }: { title: string; lines: ResetLine[]; tone: "clear" | "keep" }) {
  return (
    <div className="min-w-0 space-y-1.5">
      <h3 className="text-xs font-medium text-muted-foreground">{title}</h3>
      <ul className="space-y-1 text-xs">
        {lines.map((line) => (
          <li key={line.what} className="flex items-baseline gap-2">
            <span className={cn("size-1.5 shrink-0 rounded-full", tone === "clear" ? "bg-bad-dot" : "bg-ok-dot")} aria-hidden />
            <span>{line.what}</span>
            <span className="ml-auto font-mono tabular-nums text-muted-foreground">{line.count ?? "?"}</span>
          </li>
        ))}
      </ul>
    </div>
  );
}

export function ResetDialog({
  open,
  onOpenChange,
  onConfirm,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  onConfirm: (reset: ResetChoice) => void;
}) {
  const [scope, setScope] = useState<ResetScope>("grouping");
  const [forgetPo, setForgetPo] = useState(false);
  const preview = useQuery({
    queryKey: ["reset-preview", scope, forgetPo],
    queryFn: () => api.resetPreview({ scope, forgetPo }),
    enabled: open,
    staleTime: 0,
  });
  const shown = preview.data;

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent closeLabel="Close" className="sm:max-w-xl">
        <DialogHeader>
          <DialogTitle>Reset René&apos;s analysis?</DialogTitle>
          <DialogDescription>
            The feedback stays; what René derived from it is erased, to be rebuilt by Analysis then Prioritize. In Plane,
            only his own work items go (<code className="font-mono">external_source = po-copilot</code>): never the
            backlog, intake or comments. Same code as <code className="font-mono">make reanalyze</code>.
          </DialogDescription>
        </DialogHeader>

        <RadioGroup
          value={scope}
          onValueChange={(value) => setScope(value as ResetScope)}
          aria-label="Scope"
          className="grid gap-2 sm:grid-cols-2"
        >
          {SCOPES.map((s) => (
            <label
              key={s.id}
              htmlFor={`reset-scope-${s.id}`}
              className={cn(
                "flex cursor-pointer gap-2.5 rounded-lg border p-3 transition-colors",
                scope === s.id ? "border-foreground bg-muted/40" : "hover:bg-muted/30",
              )}
            >
              <RadioGroupItem value={s.id} id={`reset-scope-${s.id}`} className="mt-0.5" />
              <span className="min-w-0">
                <span className="block text-sm font-medium">{s.label}</span>
                <span className="mt-1 block text-xs text-muted-foreground">{s.blurb}</span>
              </span>
            </label>
          ))}
        </RadioGroup>

        <label className="flex cursor-pointer items-start gap-2.5 rounded-lg border p-3 text-sm">
          <input
            type="checkbox"
            className="mt-0.5 accent-foreground"
            checked={forgetPo}
            onChange={(e) => setForgetPo(e.target.checked)}
          />
          <span className="min-w-0">
            <span className="block font-medium">Also forget the PO&apos;s decisions</span>
            <span className="mt-1 block text-xs text-muted-foreground">
              Off: the themes and requests the PO renamed, merged, moved or placed needs into stay as they left them;
              the needs set aside « Sans suite » or « Plus tard », the readings they corrected and the feedback « hors
              analyse » stay too. On: they are cleared too, like everything else.
            </span>
          </span>
        </label>

        {preview.isPending && open ? (
          <p className="flex items-center gap-2 text-xs text-muted-foreground">
            <LoaderCircle className="size-3 animate-spin" aria-hidden /> Counting…
          </p>
        ) : preview.error ? (
          <p className="text-xs text-bad">The preview could not be read: {preview.error.message}</p>
        ) : shown ? (
          <div className="space-y-3">
            <div className="grid gap-4 sm:grid-cols-2">
              <Lines title="Clears" lines={shown.clears} tone="clear" />
              <Lines title="Keeps" lines={shown.keeps} tone="keep" />
            </div>
            <p className="text-xs">{shown.next_analysis}</p>
            {shown.plane_error && (
              <p className="text-xs text-bad">
                Plane cannot be read ({shown.plane_error}). The reset would stop there, before the database is touched.
              </p>
            )}
          </div>
        ) : null}

        <DialogFooter>
          <Button variant="outline" onClick={() => onOpenChange(false)}>
            Cancel
          </Button>
          <Button variant="destructive" disabled={!shown} onClick={() => onConfirm({ scope, forgetPo })}>
            <Eraser aria-hidden /> Reset {scope === "grouping" ? "from grouping" : "from reading"}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
