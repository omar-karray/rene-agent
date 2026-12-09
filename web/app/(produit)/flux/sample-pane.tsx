"use client";

import { Check, CircleAlert, Circle, Inbox, Loader2, RefreshCw, X } from "lucide-react";
import { useT } from "@/components/locale";
import { Button } from "@/components/ui/button";
import { Pane } from "@/components/workspace/pane";
import { stages, type StageState } from "@/lib/sample";
import { cn } from "@/lib/utils";
import type { SampleFlow } from "./sample-flow";

/*
 * The right pane while a sent customer feedback is on its way (ADR-109): « René prépare un retour client » (done in
 * the modal), « Le retour arrive par e-mail », « René le lit », each with its state. Once ingest has saved it, the page
 * switches to the guided analysis started on it; a failure says what failed, with « Réessayer » (a new feedback).
 */

type Props = {
  id: string;
  flow: SampleFlow;
  collapsible: boolean;
  collapsed: boolean;
  onToggle: () => void;
  onClose: () => void;
};

const ICONS: Record<StageState, typeof Check> = { done: Check, current: Loader2, waiting: Circle, failed: CircleAlert };

export function SamplePane({ id, flow, collapsible, collapsed, onToggle, onClose }: Props) {
  const t = useT();
  const s = t.flux.sample;
  const view = flow.view;
  const channel = view?.item?.channel;
  const label = (stage: "prepare" | "deliver" | "read") =>
    stage === "deliver" ? s.steps.deliver(channel ? s.by[channel] : "") : s.steps[stage];
  const failed = view?.step === "error" && view.yours ? view.error : null;

  return (
    <Pane
      id={id}
      label={s.paneTitle}
      title={s.paneTitle}
      icon={Inbox}
      side="right"
      count={null}
      countLabel={null}
      actions={
        <Button
          variant="ghost"
          size="icon-sm"
          aria-label={s.close}
          onClick={onClose}
          className="text-muted-foreground hover:text-foreground"
        >
          <X aria-hidden />
        </Button>
      }
      collapsible={collapsible}
      collapsed={collapsed}
      onToggle={onToggle}
      labels={t.common.panes}
      shortcut="]"
    >
      <div className="flex flex-col gap-4 p-4">
        {view && (
          <ol className="flex flex-col gap-2.5" aria-live="polite">
            {stages(view).map(({ id: stage, state }) => {
              const Icon = ICONS[state];
              return (
                <li
                  key={stage}
                  className={cn(
                    "flex items-center gap-2 text-sm",
                    state === "current" && "font-medium text-foreground",
                    state === "waiting" && "text-muted-foreground",
                    state === "failed" && "text-bad",
                  )}
                >
                  <Icon className={cn("size-4 shrink-0", state === "current" && "animate-spin")} aria-hidden />
                  <span>
                    {label(stage)}
                    {state === "current" && "…"}
                  </span>
                  <span className="sr-only">({s.stepStates[state]})</span>
                </li>
              );
            })}
          </ol>
        )}
        {view?.step === "done" && <p className="text-sm text-muted-foreground">{s.handOff}</p>}
        {failed && (
          <div role="alert" className="flex flex-col gap-2 rounded-md border border-bad-line bg-bad-subtle px-3 py-2 text-sm text-bad">
            <p>{s.errors[failed]}</p>
            {view?.detail && (
              <p className="text-xs opacity-75" lang="en">
                {t.common.technicalDetail} {view.detail}
              </p>
            )}
            <Button size="sm" variant="outline" className="self-start" onClick={flow.receive}>
              <RefreshCw aria-hidden />
              {s.retry}
            </Button>
          </div>
        )}
      </div>
    </Pane>
  );
}
