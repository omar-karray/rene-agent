"use client";

import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowRight, Undo2 } from "lucide-react";
import { useT } from "@/components/locale";
import { ActionRow } from "@/components/kit/card/action-row";
import { Note } from "@/components/kit/card/note";
import { InfoChip } from "@/components/kit/info-chip";
import { VoiceRule } from "@/components/kit/card/voice-rule";
import { Button } from "@/components/ui/button";
import { ApiError, api } from "@/lib/api";
import { invalidateAfterWrite } from "@/lib/changes";
import { formatKey } from "@/lib/keys";
import type { StoryView, UserStory } from "@/lib/product";
import {
  cardState,
  editedStory,
  fieldLines,
  proposedText,
  storyProposalOf,
  type StoryField,
  type StoryProposal,
} from "@/lib/story-lines";
import { AiText } from "../ai";
import { ErrorNote } from "../error-note";
import { PANEL_TRIGGER } from "../feedback-sheet";
import { ChatCard } from "./chat-card";
import { useOpenRef } from "./refs";
import { AtEnd, Typed, useTypingHold, useWriting, useWritten } from "./typing";

/**
 * René's card on a story (rev 2 layer 4b, plan L5.3 and L5.4): edit, set aside or delete, proposed in the chat, applied by
 * the PO's click with the story's own routes (a story is no change operation, ADR-114): Appliquer sends `edit` (the
 * words saved, the story waits at its review again, nothing sent) or `set_aside` to `POST /stories/{id}/resume`, or
 * `DELETE /stories/{id}` (soft, « Annuler » restores it). The send to Plane is never here: only the story card's own
 * button (hard rule 4).
 *
 * The card keeps no row of its own: where it stands is read from the story now (`cardState`), so a reload shows it
 * applied, still to decide, or past. « Ignorer » leaves the story as it is; it lasts for the page. The kit's card
 * (`ChatCard`): waiting, an outline card with Appliquer · Ignorer in its footer band; decided, it compacts to its head
 * (its state chip) and « Annuler » while a deletion can be undone. What the click did is René's reaction in the thread,
 * below (René logic 2): the story's own event for Appliquer and Annuler (`chat-view.ts` `splitHeard`), code's line
 * under the card for Ignorer, which the server does not record.
 *
 * `raw`: the chip's `story_proposal` as the API sent it; a malformed one shows nothing.
 */
export function StoryProposalCard({ raw }: { raw: unknown }) {
  const proposal = storyProposalOf(raw);
  return proposal && <ProposalOnStory proposal={proposal} />;
}

function ProposalOnStory({ proposal }: { proposal: StoryProposal }) {
  const t = useT();
  const w = t.chat.storyLines;
  const p = t.changes.proposal;
  const queryClient = useQueryClient();
  const openRef = useOpenRef();
  const storyId = proposal.story_id;
  const key = formatKey("story", storyId);
  const story = useQuery({ queryKey: ["story", storyId], queryFn: () => api.story(storyId), retry: false });
  const [ignored, setIgnored] = useState(false);
  const [restored, setRestored] = useState(false);
  const writing = useWriting();
  const written = useWritten();
  useTypingHold("000", writing && story.isPending);

  const refresh = (view?: Partial<StoryView>) => {
    if (view) queryClient.setQueryData<StoryView>(["story", storyId], (now) => (now ? { ...now, ...view } : now));
    void queryClient.invalidateQueries({ queryKey: ["story", storyId] });
    void invalidateAfterWrite(queryClient, "story"); // the stories screens, its request, the plan
  };
  const apply = useMutation({
    mutationFn: async (now: UserStory) => {
      if (proposal.kind === "edit") return api.editStory(storyId, { story: editedStory(now, proposal) });
      if (proposal.kind === "set_aside") return api.resumeStory(storyId, "set_aside");
      return api.deleteStory(storyId);
    },
    onSuccess: (outcome) => {
      setRestored(false);
      refresh(outcome);
    },
    onError: () => refresh(), // refused (409): the story moved on meanwhile; show the card as it stands now
  });
  const undo = useMutation({
    mutationFn: () => api.restoreStory(storyId),
    onSuccess: (outcome) => {
      setRestored(true);
      refresh(outcome);
    },
  });

  const gone = story.isError && story.error instanceof ApiError && story.error.status === 404;
  if (story.isPending) return <p className="text-xs text-muted-foreground">{t.chat.story.loading}</p>;
  if (story.isError && !gone) return <ErrorNote error={story.error} />;
  const now = gone ? null : (story.data ?? null);
  const state = restored ? "waiting" : cardState(proposal, now);
  const status = ignored && state === "waiting" ? "rejected" : state;
  const answerable = status === "waiting" && now !== null && !restored;

  const open = answerable && !ignored;
  return (
    <>
    <ChatCard
      kind={open ? "draft" : "decided"}
      head={
        <>
          <h3 className="flex min-w-0 flex-wrap items-baseline gap-x-2 font-semibold">
            <span>
              <Typed at="000" text={w.titles[proposal.kind]} />
            </span>
            {/* The story opens in the side panel, beside René's window: the page stays where it is. */}
            <button
              type="button"
              onClick={() => openRef({ type: "story", id: storyId })}
              aria-label={t.chat.story.openEditorLabel(key)}
              aria-haspopup="dialog"
              {...{ [PANEL_TRIGGER]: "" }}
              className="rounded font-mono text-xs font-medium text-muted-foreground underline-offset-4 outline-none hover:underline focus-visible:ring-3 focus-visible:ring-ring/50"
            >
              <Typed at="001" text={key} />
            </button>
          </h3>
          <AtEnd>
            <InfoChip>{p.statuses[status]}</InfoChip>
          </AtEnd>
        </>
      }
      footer={
        answerable &&
        !ignored && (
          <ActionRow
            disabled={apply.isPending || !written}
            actions={[
              { id: "apply", label: apply.isPending ? p.applying : p.apply, tone: "primary", onSelect: () => apply.mutate(now.story) },
              { id: "reject", label: p.reject, tone: "quiet", onSelect: () => setIgnored(true) },
            ]}
          />
        )
      }
    >
      {open && proposal.kind === "edit" && proposal.before && proposal.after && (
        <EditDiff before={proposal.before} after={proposal.after} fields={proposal.changed ?? []} />
      )}

      {answerable && !ignored && (
        <AtEnd>
          <Note align="start">{proposedText(proposal, w)}</Note>
        </AtEnd>
      )}

      {!restored && status === "applied" && proposal.kind === "delete" && now !== null && (
        <div className="flex justify-end">
          <Button size="xs" variant="outline" disabled={undo.isPending} onClick={() => undo.mutate()}>
            <Undo2 aria-hidden />
            {undo.isPending ? w.undoing : w.undo}
          </Button>
        </div>
      )}
      {status === "stale" && <p className="text-xs text-muted-foreground">{w.stale}</p>}
      {apply.isError && <ErrorNote error={apply.error} byStatus={{ 409: w.stale }} />}
      {undo.isError && <ErrorNote error={undo.error} />}
    </ChatCard>
    {/* « Ignorer »: no event to hear, code's line here, under the card (René logic 2) */}
    {ignored && state === "waiting" && (
      <VoiceRule className="text-sm leading-relaxed">
        <p role="status">{t.chat.organise.ignored}</p>
      </VoiceRule>
    )}
    </>
  );
}

/** An edit's fields, before → after: the words as they stand (muted), René's words after (violet). */
function EditDiff({ before, after, fields }: { before: UserStory; after: UserStory; fields: readonly StoryField[] }) {
  const t = useT();
  const s = t.stories.fields;
  const p = t.changes.proposal;
  const labels: Record<StoryField, string> = {
    title: s.title,
    as_a: s.as_a,
    i_want: s.i_want,
    so_that: s.so_that,
    acceptance_criteria: s.criteria,
    out_of_scope: s.out_of_scope,
    dependencies: s.dependencies,
    open_questions: s.open_questions,
  };
  const criterion = (c: { given: string; when: string; then: string }) =>
    `${s.given} ${c.given}, ${s.when} ${c.when}, ${s.then} ${c.then}`;
  return (
    <div className="flex flex-col gap-3">
      {fields.map((field) => (
        <section key={field} className="flex flex-col gap-1">
          <h4 className="text-xs font-medium text-muted-foreground first-letter:uppercase">{labels[field]}</h4>
          <div className="grid grid-cols-[auto_1fr] items-baseline gap-x-2 gap-y-1">
            <span className="text-xs text-muted-foreground">{p.before}</span>
            <ul className="space-y-0.5 text-muted-foreground line-through decoration-muted-foreground/50" lang="fr">
              {fieldLines(before, field, criterion).map((line, i) => (
                <li key={i}>{line}</li>
              ))}
            </ul>
            <span className="flex items-center gap-1 text-xs text-muted-foreground">
              <ArrowRight className="size-3" aria-hidden />
              {p.after}
            </span>
            <ul className="space-y-0.5">
              {fieldLines(after, field, criterion).map((line, i) => (
                <li key={i}>
                  <AiText lang="fr">{line}</AiText>
                </li>
              ))}
            </ul>
          </div>
        </section>
      ))}
    </div>
  );
}
