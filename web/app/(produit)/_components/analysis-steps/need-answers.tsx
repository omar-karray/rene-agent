"use client";

import { Ban, MoreHorizontal, Repeat2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuRadioGroup,
  DropdownMenuRadioItem,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { useT } from "@/components/locale";
import { useApply, type OperationArgs } from "@/lib/changes";
import { RESOLUTIONS, type NeedView, type Resolution } from "@/lib/product";
import { DESTRUCTIVE_ITEM } from "../edit/need-edit";
import { useShowDone } from "../edit/done";
import type { StageNote } from "./stage-note";

/*
 * A need's one-click answers during the two-step analysis's first step (ADR-127, board 3): judge it otherwise (the
 * PO's verdict over grounding's, `judge_need`), make it a bug or a feature (`edit_need`'s kind), remove it
 * (`delete_need`). The same menu in the chat's card and in the panel: each answer is applied at once, in the thread
 * when one is open, and told there by code (`StageNote`). Its words are edited in the panel only (R5's marked edit).
 */

export function NeedAnswers({ need, n, stage }: { need: NeedView; n: number; stage: StageNote | null }) {
  const t = useT();
  const w = t.chat.guided.stage;
  const apply = useApply();
  const showDone = useShowDone();
  const run = (args: OperationArgs, said: string) => {
    const threadId = stage?.threadId ?? null;
    apply.mutate(threadId ? { args, threadId } : args, {
      onSuccess: (view) => {
        showDone(view);
        stage?.note(view, n, said);
      },
    });
  };
  const other = need.kind === "bug" ? "feature" : "bug";
  return (
    <DropdownMenu modal={false}>
      <DropdownMenuTrigger asChild>
        <Button
          variant="ghost"
          size="icon-xs"
          className="text-muted-foreground hover:text-foreground"
          aria-label={w.menu.label(n)}
          disabled={apply.isPending}
        >
          <MoreHorizontal aria-hidden />
        </Button>
      </DropdownMenuTrigger>
      <DropdownMenuContent align="end" className="min-w-56">
        <DropdownMenuLabel className="text-xs text-muted-foreground">{w.menu.judge}</DropdownMenuLabel>
        <DropdownMenuRadioGroup
          value={need.resolution ?? ""}
          onValueChange={(value) => {
            const verdict = value as Resolution;
            if (verdict === need.resolution) return;
            run(
              { operation: "judge_need", need: need.id, resolution: verdict },
              w.said.judged(n, t.feedback.resolutions[verdict]),
            );
          }}
        >
          {RESOLUTIONS.map((verdict) => (
            <DropdownMenuRadioItem key={verdict} value={verdict}>
              {t.feedback.resolutions[verdict]}
            </DropdownMenuRadioItem>
          ))}
        </DropdownMenuRadioGroup>
        <DropdownMenuSeparator />
        <DropdownMenuItem
          onSelect={() =>
            run({ operation: "edit_need", need: need.id, kind: other }, w.said.route(n, t.catalogue[other]))
          }
        >
          <Repeat2 aria-hidden />
          {t.catalogue[other]}
        </DropdownMenuItem>
        <DropdownMenuSeparator />
        <DropdownMenuItem className={DESTRUCTIVE_ITEM} onSelect={() => run({ operation: "delete_need", need: need.id }, w.said.removed(n))}>
          <Ban aria-hidden />
          <span className="flex flex-col">
            <span>{w.menu.remove}</span>
            <span className="text-[11px] text-muted-foreground">{w.menu.removeHint}</span>
          </span>
        </DropdownMenuItem>
      </DropdownMenuContent>
    </DropdownMenu>
  );
}
