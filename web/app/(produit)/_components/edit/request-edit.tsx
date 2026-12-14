"use client";

import { useState } from "react";
import { ArrowLeftRight, ArrowRight } from "lucide-react";
import { Tag } from "@/components/kit/panel/tag";
import { Button } from "@/components/ui/button";
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";
import type { NeedKind } from "@/lib/changes";
import type { Dictionary } from "@/lib/i18n/fr";
import { formatKey } from "@/lib/keys";
import { otherKind, reclassifyBody } from "@/lib/po-edits";
import { ChangeDialog } from "./change-dialog";

/*
 * A request's kind, feature ↔ bug (`reclassify`, LB.1, ADR-119), beside its kind tag at the top of the request panel
 * (R5). A feature is ranked by RICE, a bug triaged by severity; its needs follow. The API refuses a feature the PO
 * prioritised (`has_po_priority`): the dialog says why.
 */
export function KindSwitch({ request, t }: { request: { id: number; kind: NeedKind }; t: Dictionary }) {
  const k = t.changes.po.kind;
  const [open, setOpen] = useState(false);
  const key = formatKey("request", request.id);
  return (
    <>
      <Tooltip>
        <TooltipTrigger asChild>
          <Button
            variant="ghost"
            size="icon-xs"
            className="-my-1 text-muted-foreground hover:text-foreground"
            aria-label={k.changeLabel(key)}
            onClick={() => setOpen(true)}
          >
            <ArrowLeftRight aria-hidden />
          </Button>
        </TooltipTrigger>
        <TooltipContent>{k.change}</TooltipContent>
      </Tooltip>
      {open && (
        <ChangeDialog operation="reclassify" subject={key} args={reclassifyBody(request.id, request.kind)} onOpenChange={setOpen} t={t}>
          <p className="flex items-center gap-2 text-sm">
            <Tag tone="neutral">{t.catalogue[request.kind]}</Tag>
            <ArrowRight aria-hidden className="size-3.5 text-muted-foreground" />
            <Tag tone="neutral">{t.catalogue[otherKind(request.kind)]}</Tag>
          </p>
        </ChangeDialog>
      )}
    </>
  );
}
