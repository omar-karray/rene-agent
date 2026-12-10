"use client";

import { useQuery } from "@tanstack/react-query";
import { GenModelChip } from "@/components/generated";
import { Skeleton } from "@/components/ui/skeleton";
import { QueryError } from "@/app/console/_components/status";
import { CopyButton } from "@/components/bench/copy-button";
import { SETS_KEY } from "@/components/bench/sets/api";
import { reneSetsApi, type ReneSet } from "./api";
import { layerName, RENE_SETS } from "./words";

const W = RENE_SETS.details;
const BOX = "space-y-2 rounded-xl border bg-muted/20 px-4 py-3 text-xs text-muted-foreground";

/** A set taken from a conversation: its thread, and what its sessions do with it. */
function ThreadDetails({ qs }: { qs: ReneSet & { from_thread: NonNullable<ReneSet["from_thread"]> } }) {
  return (
    <section aria-label={W.label(qs.set)} className={BOX}>
      <p className="flex flex-wrap items-center gap-x-2">
        {W.thread(qs.from_thread.thread_id, qs.from_thread.title ?? null)}
        <CopyButton text={qs.from_thread.thread_id} label={W.copyThread} />
      </p>
      <p>{W.threadHow(qs.questions.length, qs.model)}</p>
    </section>
  );
}

/** How one of René's sets was made: the writer, its cost, the state it read, the PO's aim, what was dropped. Pure. */
export function SetDetailsView({ qs }: { qs: ReneSet }) {
  if (qs.from_thread) return <ThreadDetails qs={{ ...qs, from_thread: qs.from_thread }} />;
  const { settings, state } = qs;
  const aimed = settings.categories || settings.tools || settings.subjects.length > 0 || settings.follow_ups > 0;
  return (
    <section aria-label={W.label(qs.set)} className={BOX}>
      <div className="flex flex-wrap items-center gap-x-4 gap-y-1 tabular-nums">
        <GenModelChip provider={qs.provider} model={qs.model} />
        <span>{W.cost(qs.usage.calls, W.tokens(qs.usage.input_tokens, qs.usage.output_tokens), qs.seconds, settings.seed)}</span>
        <span>{W.state(state.analysis_run, state.prioritize_run, state.feedback, state.ranked)}</span>
        <span className="font-mono">
          {Object.entries(qs.prompts)
            .map(([name, version]) => `${name} v${version}`)
            .join(" · ")}
        </span>
      </div>
      {aimed && (
        <p className="flex flex-wrap gap-x-4 gap-y-1">
          <span className="text-[11px] tracking-wide uppercase">{W.aimed}</span>
          {settings.categories && <span>{W.categories(settings.categories)}</span>}
          {settings.tools && <span className="font-mono">{settings.tools.join(" · ")}</span>}
          {settings.subjects.length > 0 && <span className="font-mono">{settings.subjects.join(" · ")}</span>}
          {settings.follow_ups > 0 && <span>{W.followUps(settings.follow_ups)}</span>}
        </p>
      )}
      {settings.instruction && (
        <p className="text-foreground">
          <span className="mr-2 text-[11px] tracking-wide text-muted-foreground uppercase">{W.instruction}</span>
          <q lang="fr">{settings.instruction}</q>
        </p>
      )}
      {(qs.shortfall.length > 0 || qs.dropped.length > 0) && (
        <ul className="space-y-0.5 text-warn">
          {qs.shortfall.map((s) => (
            <li key={s.layer}>{W.shortfall(layerName(s.layer), s.got, s.asked)}</li>
          ))}
          {qs.dropped.map((d) => (
            <li key={d.index}>
              {W.dropped(Boolean(qs.source), d.angle)} <span lang="fr">{d.reason}</span>
            </li>
          ))}
        </ul>
      )}
      {qs.imported_from && <p>{W.imported(qs.imported_from.set ?? null, qs.imported_from.provider ?? null)}</p>}
      {qs.source && <p>{W.source(qs.source.version, qs.source.path, qs.source.resolved_at, qs.source.supersedes)}</p>}
      {!qs.source && qs.copy_of && <p>{W.copy(qs.copy_of)}</p>}
      <p>
        {W.terminalHint} <code className="font-mono">{W.terminal(qs.source?.key ?? qs.set)}</code>
      </p>
    </section>
  );
}

/** The row's unfolded part on the Sets page: the set read whole, then drawn. */
export function ReneSetDetails({ setId }: { setId: string }) {
  const qs = useQuery({ queryKey: [...SETS_KEY, "set", setId], queryFn: () => reneSetsApi.set(setId) });
  if (qs.error) return <QueryError error={qs.error} />;
  if (!qs.data) return <Skeleton className="h-16" aria-label={W.loading} />;
  return <SetDetailsView qs={qs.data} />;
}
