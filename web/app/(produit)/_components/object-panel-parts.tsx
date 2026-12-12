"use client";

import type { ReactNode } from "react";
import { Flag } from "lucide-react";
import { Callout } from "@/components/kit/panel/callout";
import { Fold } from "@/components/kit/panel/fold";
import { StateMark } from "@/components/kit/panel/state-mark";
import { Skeleton } from "@/components/ui/skeleton";
import { targetKey, useHistory, type TargetType } from "@/lib/changes";
import type { Dictionary } from "@/lib/i18n/fr";
import type { GeneratedBy } from "@/lib/product";
import { AiChip } from "./ai";
import { ChangeHistory } from "./changes";
import { FeedbackRef } from "./feedback-sheet";

/*
 * The pieces the request and theme panels share, in the feedback panel's direction (design-2/object-panels/spec.md):
 * René's state line over what he wrote, the flag as a calm callout (W-A) naming the flagged feedback, « Détails »
 * folded at the foot with the change history, and the panel's own shape while it loads.
 */

/** René's line over what he wrote of the object: his mark, « Synthèse de René », the run that wrote it; then the text. */
export function ReneWrote({ by, t, children }: { by: GeneratedBy | null | undefined; t: Dictionary; children: ReactNode }) {
  return (
    <section className="flex flex-col gap-2" lang="fr">
      <div className="flex min-h-6 items-center gap-2">
        <h3 className="flex min-w-0 flex-1 items-center text-sm font-medium" lang={undefined}>
          <StateMark state="done" label={t.objects.panel.summary} />
        </h3>
        <AiChip by={by} showRun />
      </div>
      {children}
    </section>
  );
}

/**
 * Feedback whose words were addressed to an AI (W-A): one calm sentence, « Pourquoi ? » for the longer reason, and the
 * flagged feedback's keys, each opening its message in the panel (as data).
 */
export function FlaggedCallout({
  of,
  ids,
  t,
}: {
  of: "request" | "theme";
  ids: readonly number[];
  t: Dictionary;
}) {
  if (ids.length === 0) return null;
  return (
    <Callout
      icon={Flag}
      title={ids.length > 1 ? t.objects.theme.flagged : t.themes.flagged}
      more={t.themes.flaggedWhy}
      moreLabel={t.feedback.flag.why}
      lessLabel={t.feedback.readLess}
      footer={ids.map((id) => (
        <FeedbackRef key={id} id={id} />
      ))}
    >
      {t.objects.panel.flaggedBody[of](ids.length)}
    </Callout>
  );
}

/** « Détails », folded at the panel's foot: closed, how many changes; open, the change history and its « Annuler ». */
export function ObjectDetails({ type, id, t }: { type: TargetType; id: number; t: Dictionary }) {
  const history = useHistory(targetKey(type, id));
  return (
    <Fold
      label={t.objects.panel.details}
      summary={history.data ? t.objects.panel.changes(history.data.length) : undefined}
      className="launcher-clear [--clear-pad:0px]"
    >
      <ChangeHistory type={type} id={id} framed={false} />
    </Fold>
  );
}

/** The panel's own shape while the object loads (the header is real at once: its key is in the address). */
export function ObjectPanelSkeleton({ cards = 2 }: { cards?: number }) {
  return (
    <div aria-hidden className="flex flex-col gap-6">
      <div className="flex gap-2">
        <Skeleton className="h-4 w-24 rounded-md" />
        <Skeleton className="h-4 w-40 rounded-md" />
        <Skeleton className="h-4 w-28 rounded-md" />
      </div>
      <div className="flex flex-col gap-2.5">
        <Skeleton className="h-3.5 w-40" />
        {["w-full", "w-11/12", "w-2/3"].map((w) => (
          <Skeleton key={w} className={`h-3 ${w}`} />
        ))}
      </div>
      <div className="flex flex-col gap-2">
        {["w-1/2", "w-2/3", "w-3/5"].map((w) => (
          <Skeleton key={w} className={`h-3 ${w}`} />
        ))}
      </div>
      <div className="flex flex-col gap-2">
        {Array.from({ length: cards }, (_, i) => (
          <Skeleton key={i} className="h-24 w-full rounded-lg" />
        ))}
      </div>
    </div>
  );
}
