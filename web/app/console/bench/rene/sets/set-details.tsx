"use client";

import { GenModelChip } from "@/components/generated";
import { CopyButton } from "@/components/bench/copy-button";
import type { QuestionSet } from "@/components/bench/sets/api";
import type { ReneSet } from "./api";
import { layerName, RENE_SETS } from "./words";

/*
 * How the set in use was made, under the generator's form in the bench's sets card (lane D): the writer, its cost, the
 * state it read, the PO's aim and instruction, what was dropped; an imported set's origin, a lead source's version, a
 * copy's original; a set taken from a conversation (TC.31): its thread, and what its sessions do with it. The bench
 * reads the set as every set; the API serves it whole, with what René's generator records beside its questions.
 */

const W = RENE_SETS.details;
const BOX = "rounded-xl border bg-muted/20 px-4 py-3 text-xs text-muted-foreground";

/** A set from a conversation: its thread, and what its sessions do with it. */
function ThreadDetails({ qs, thread }: { qs: ReneSet; thread: NonNullable<ReneSet["from_thread"]> }) {
  const recorded = (qs.questions as { recorded?: unknown }[]).filter((q) => q.recorded).length;
  return (
    <section aria-label={W.label} className={`space-y-1 ${BOX}`}>
      <p className="flex flex-wrap items-center gap-x-2 gap-y-1">
        {W.takenFrom} <code className="font-mono text-foreground">{thread.thread_id}</code>
        <CopyButton text={thread.thread_id} label={W.copyThread} />
        {thread.title && (
          <q lang="fr" className="text-foreground">
            {thread.title}
          </q>
        )}
      </p>
      <p>{W.threadHow(recorded, qs.questions.length, qs.model)}</p>
    </section>
  );
}

/** A lead source resolved on a state (TC.32): which file, which version, when; or the set a copy came from. */
function Lineage({ qs }: { qs: ReneSet }) {
  if (qs.source) {
    return (
      <p>
        {W.version(qs.source.version)} <code className="font-mono text-foreground">{qs.source.path}</code>
        {W.resolvedOn(qs.source.resolved_at)}
        {qs.source.supersedes && (
          <>
            {" "}
            ({W.supersedes} <code className="font-mono">{qs.source.supersedes}</code>)
          </>
        )}
        {W.sourceTail}
      </p>
    );
  }
  if (qs.copy_of) {
    return (
      <p>
        {W.copyOf} <code className="font-mono text-foreground">{qs.copy_of}</code>
        {W.copyTail}
      </p>
    );
  }
  return null;
}

/** How the set in use was made. `qs` is the set as the bench read it: the API serves René's fields with it. */
export function SetDetails({ qs: set }: { qs: QuestionSet }) {
  const qs = set as ReneSet;
  if (qs.from_thread) return <ThreadDetails qs={qs} thread={qs.from_thread} />;
  const { settings, state, usage } = qs;
  const subjects = settings?.subjects ?? [];
  return (
    <section aria-label={W.label} className={`space-y-2 ${BOX}`}>
      <div className="flex flex-wrap items-center gap-x-4 gap-y-1 tabular-nums">
        <GenModelChip provider={qs.provider} model={qs.model} />
        {usage && settings && <span>{W.cost(usage.calls, W.tokens(usage.input_tokens, usage.output_tokens), qs.seconds, settings.seed)}</span>}
        {state && <span>{W.state(state.analysis_run, state.prioritize_run, state.feedback, state.ranked)}</span>}
        <span className="font-mono">
          {Object.entries(qs.prompts ?? {})
            .map(([name, version]) => `${name} v${version}`)
            .join(" · ")}
        </span>
      </div>
      {settings && (settings.categories || settings.tools || subjects.length > 0 || (settings.follow_ups ?? 0) > 0) && (
        <p className="flex flex-wrap gap-x-4 gap-y-1">
          <span className="text-[11px] tracking-wide uppercase">{W.aimed}</span>
          {settings.categories && <span>{W.categories(settings.categories)}</span>}
          {settings.tools && <span className="font-mono">{settings.tools.join(" · ")}</span>}
          {subjects.length > 0 && <span className="font-mono">{subjects.join(" · ")}</span>}
          {(settings.follow_ups ?? 0) > 0 && <span>{W.followUps(settings.follow_ups)}</span>}
        </p>
      )}
      {settings?.instruction && (
        <p className="text-foreground">
          <span className="mr-2 text-[11px] tracking-wide text-muted-foreground uppercase">{W.instruction}</span>
          <q lang="fr">{settings.instruction}</q>
        </p>
      )}
      {((qs.shortfall ?? []).length > 0 || (qs.dropped ?? []).length > 0) && (
        <ul className="space-y-0.5 text-warn">
          {(qs.shortfall ?? []).map((s) => (
            <li key={s.layer}>{W.shortfall(layerName(s.layer), s.got, s.asked)}</li>
          ))}
          {(qs.dropped ?? []).map((d) => (
            <li key={d.index}>
              {W.dropped(Boolean(qs.source), d.angle)} <span lang="fr">{d.reason}</span>
            </li>
          ))}
        </ul>
      )}
      {qs.imported_from && (
        <p>
          {W.importedFrom}{" "}
          {qs.imported_from.set ? <code className="font-mono">{qs.imported_from.set}</code> : W.noSetId}
          {W.importedTail(qs.imported_from.provider ?? null)}
        </p>
      )}
      <Lineage qs={qs} />
      <p>
        {W.terminalHint} <code className="font-mono">{W.terminal(qs.source?.key ?? qs.set)}</code>.
      </p>
    </section>
  );
}
