"use client";

import { useSyncExternalStore, type ReactNode } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowRight, PauseCircle, Trash2, Undo2 } from "lucide-react";
import { useT } from "@/components/locale";
import { ActionRow } from "@/components/kit/card/action-row";
import { Note } from "@/components/kit/card/note";
import { VoiceRule } from "@/components/kit/card/voice-rule";
import { InfoChip } from "@/components/kit/info-chip";
import { MarkedText } from "@/components/kit/marked/marked-text";
import { ReneMark } from "@/components/kit/rene-mark";
import { Button } from "@/components/ui/button";
import { api } from "@/lib/api";
import { invalidateAfterWrite } from "@/lib/changes";
import { formatKey } from "@/lib/keys";
import type { StoryAction, StoryView } from "@/lib/product";
import { reneStory, storyByPo } from "@/lib/story-edit";
import { editingNow, requestEdit, subscribeEditing } from "@/lib/story-editing";
import { storyLineText, type StoryLine } from "@/lib/story-lines";
import { cn } from "@/lib/utils";
import { AiBlock, AiChip, PoChip } from "../ai";
import { ErrorNote } from "../error-note";
import { FeedbackRefs, PANEL_TRIGGER } from "../feedback-sheet";
import { ChatCard, ChatCardLoading } from "./chat-card";
import { useOpenRef } from "./refs";
import { AtEnd, Typed, useTypingHold, useWriting, useWritten } from "./typing";

const at = (...path: number[]) => path.map((n) => String(n).padStart(3, "0")).join(".");

/** The answers the card sends to `POST /stories/{id}/resume` (the graph's review, AGENTS.md rule 4). */
type CardAction = Extract<StoryAction, "approve" | "regenerate" | "set_aside" | "take_back">;

/**
 * A story the chat drafted (`draft_story`), read from `GET /stories/{id}` and shown whole: the PO reads every line
 * before deciding. René's words in his violet; once the PO saved theirs in the panel, their words on their band
 * against René's last text (`story_rene`) and their « Vous » chip beside René's.
 *
 * Footer A (board 7, the owner's pick), text only, one row: « Valider tel quel », the only high-contrast one, the same
 * `resume` as the panel, the only path to Plane; « Modifier » opens the story in the side panel in edit mode (never an
 * edit in the card); « Régénérer », a new draft from the same evidence, the footer held while it runs; « ··· » holds
 * « Laisser de côté » (kept, taken back with « Reprendre ») and « Supprimer » in red (soft, « Annuler » restores it).
 *
 * Decided, it compacts to its head: « En modification » while the panel edits it (« Ouvrir le panneau » and René's
 * line under it), « De côté » with « Reprendre », « Supprimée » (the title struck) with « Annuler », or its status. What
 * a click did is René's reaction in the thread, below (René logic 2, `chat-view.ts` `splitHeard`): the story's own
 * event, never a line inside the card. The panel is opened by the PO's click only.
 *
 * Rev 2 layer 4b: `line`, the card's line code writes (« La story US-s est prête … »), above it in René's rule; and
 * before the PO's click, what the send carries (L5.6), as a note.
 */
export function StoryCard({ storyId, line }: { storyId: number; line?: StoryLine | null }) {
  const t = useT();
  const s = t.stories;
  const c = t.chat.story;
  const queryClient = useQueryClient();
  const openRef = useOpenRef();
  const story = useQuery({ queryKey: ["story", storyId], queryFn: () => api.story(storyId), retry: false });
  const editing = useSyncExternalStore(subscribeEditing, editingNow, editingNow).has(storyId);
  const settle = (view?: Partial<StoryView>) => {
    if (view) queryClient.setQueryData<StoryView>(["story", storyId], (now) => (now ? { ...now, ...view } : now));
    void queryClient.invalidateQueries({ queryKey: ["story", storyId] });
    void invalidateAfterWrite(queryClient, "story"); // the stories screens, its request, the plan
  };
  const decide = useMutation({
    mutationFn: (action: CardAction) => api.resumeStory(storyId, action),
    onSuccess: ({ status, waiting, story: text, push_error }) => settle({ status, waiting, story: text, push_error }),
    onError: () => settle(), // refused (409): the story moved on meanwhile; show the card as it stands now
  });
  const remove = useMutation({ mutationFn: () => api.deleteStory(storyId), onSuccess: ({ deleted_at }) => settle({ deleted_at }) });
  const restore = useMutation({ mutationFn: () => api.restoreStory(storyId), onSuccess: () => settle({ deleted_at: null }) });

  // René writes the story in a live turn (typing.tsx): its frame first, its lines in order, its answers once it is whole.
  const writing = useWriting();
  const written = useWritten();
  useTypingHold("000", writing && story.isPending);
  if (story.isPending) {
    if (!writing) return <p className="text-xs text-muted-foreground">{c.loading}</p>;
    return <ChatCardLoading label={c.loading} />;
  }
  if (story.isError) return <ErrorNote error={story.error} byStatus={{ 404: s.errors.notFound }} />;
  const view = story.data;
  const { story: body, status, generated_by } = view;
  const key = formatKey("story", storyId);
  const open = () => openRef({ type: "story", id: storyId });
  const edit = () => {
    requestEdit(storyId); // the panel opens in edit mode (lib/story-editing.ts)
    open();
  };
  const pending = decide.isPending ? decide.variables : null;
  const deleted = Boolean(view.deleted_at);
  // « Régénérer » runs the whole draft again (about a minute): the body shimmers, the footer waits.
  const rewriting = !deleted && (pending === "regenerate" || (status === "draft" && !view.waiting));
  const waiting = view.waiting && !deleted && !rewriting;
  const folded = waiting && editing;
  const busy = decide.isPending || remove.isPending || restore.isPending || !written;
  const byPo = storyByPo(view);
  const rene = reneStory(view);

  const chip = deleted
    ? c.deleted
    : rewriting
      ? c.rewriting
      : folded
        ? c.editing
        : s.statuses[status];
  const words = (path: string, base: string, text: string): ReactNode =>
    byPo ? <MarkedText base={base} value={text} words={t.changes.po.marked} /> : <Typed at={path} text={text} />;

  return (
    <>
      {line && (
        <VoiceRule className="text-sm">
          <p>{storyLineText(line, t.chat.storyLines)}</p>
        </VoiceRule>
      )}
      <ChatCard
        kind={waiting && !folded ? "draft" : "decided"}
        aria-busy={rewriting || undefined}
        head={
          // The title whole on its line; under it the key (it opens the side panel, as a story key in the chat does),
          // who wrote it, and where it stands.
          <div className="flex min-w-0 flex-col gap-1">
            <h3
              className={cn("font-semibold leading-snug", deleted && "text-muted-foreground line-through decoration-muted-foreground/60")}
              lang="fr"
            >
              {byPo && !deleted ? (
                <MarkedText base={rene.title} value={body.title} words={t.changes.po.marked} agentClassName="" />
              ) : (
                <Typed at={at(0)} text={body.title} />
              )}
            </h3>
            <AtEnd>
              <span className="flex flex-wrap items-center gap-1.5">
                <button
                  type="button"
                  onClick={open}
                  aria-label={c.openEditorLabel(key)}
                  aria-haspopup="dialog"
                  {...{ [PANEL_TRIGGER]: "" }}
                  className="rounded font-mono text-xs font-medium text-muted-foreground underline-offset-4 outline-none hover:underline focus-visible:ring-3 focus-visible:ring-ring/50"
                >
                  {key}
                </button>
                <AiChip by={generated_by} />
                {byPo && <PoChip />}
                <InfoChip className={cn(rewriting && "gap-1 text-ai")}>
                  {rewriting && <ReneMark size={12} tone="current" motion="working" />}
                  {chip}
                </InfoChip>
                {folded && (
                  <Button size="xs" variant="ghost" className="ml-auto" onClick={open} {...{ [PANEL_TRIGGER]: "" }}>
                    <ArrowRight aria-hidden />
                    {c.openPanel}
                  </Button>
                )}
                {deleted && (
                  <Button size="xs" variant="outline" className="ml-auto" disabled={restore.isPending} onClick={() => restore.mutate()}>
                    <Undo2 aria-hidden />
                    {restore.isPending ? c.undoing : c.undo}
                  </Button>
                )}
                {!deleted && status === "set_aside" && (
                  <Button
                    size="xs"
                    variant="outline"
                    className="ml-auto"
                    disabled={decide.isPending}
                    onClick={() => decide.mutate("take_back")}
                  >
                    <Undo2 aria-hidden />
                    {pending === "take_back" ? c.takingBack : c.takeBack}
                  </Button>
                )}
              </span>
            </AtEnd>
          </div>
        }
        footer={
          (waiting || rewriting) &&
          !folded && (
            <ActionRow
              disabled={busy || rewriting}
              actions={[
                {
                  id: "approve",
                  label: pending === "approve" ? c.approving : c.approve,
                  tone: "primary",
                  onSelect: () => decide.mutate("approve"),
                },
                { id: "edit", label: c.edit, onSelect: edit },
                { id: "regenerate", label: c.regenerate, tone: "quiet", onSelect: () => decide.mutate("regenerate") },
              ]}
              menu={{
                label: pending === "set_aside" ? c.settingAside : remove.isPending ? c.deleting : c.more,
                ariaLabel: c.moreLabel(key),
                items: [
                  {
                    id: "set_aside",
                    label: c.setAside,
                    description: c.setAsideHint,
                    icon: PauseCircle,
                    onSelect: () => decide.mutate("set_aside"),
                  },
                  {
                    id: "delete",
                    label: c.delete,
                    description: c.deleteHint,
                    icon: Trash2,
                    danger: true,
                    onSelect: () => remove.mutate(),
                  },
                ],
              }}
            />
          )
        }
      >
        {rewriting && (
          <div aria-hidden className="flex flex-col gap-2">
            {[100, 92, 96, 70, 84].map((width) => (
              <span key={width} className="chip-shimmer block h-3.5 rounded-sm" style={{ width: `${width}%` }} />
            ))}
          </div>
        )}
        {waiting && !folded && (
          <AiBlock className="flex flex-col gap-3">
            <p className="leading-relaxed">
              <span className="text-muted-foreground">
                <Typed at={at(1, 0)} text={s.fields.as_a} />
              </span>{" "}
              <span className="text-ai">{words(at(1, 1), rene.as_a, body.as_a)},</span>{" "}
              <span className="text-muted-foreground">
                <Typed at={at(1, 2)} text={s.fields.i_want} />
              </span>{" "}
              <span className="text-ai">{words(at(1, 3), rene.i_want, body.i_want)}</span>{" "}
              <span className="text-muted-foreground">
                <Typed at={at(1, 4)} text={s.fields.so_that} />
              </span>{" "}
              <span className="text-ai">{words(at(1, 5), rene.so_that, body.so_that)}</span>
            </p>
            <section>
              <h4 className="text-xs font-medium text-muted-foreground">
                <Typed at={at(2, 0)} text={s.fields.criteria} />
              </h4>
              <ol className="mt-1 list-decimal space-y-1 pl-5 marker:text-muted-foreground">
                {body.acceptance_criteria.map((criterion, i) => {
                  const base = rene.acceptance_criteria[i];
                  return (
                    <li key={i}>
                      <span className="text-muted-foreground">
                        <Typed at={at(2, i + 1, 0)} text={s.fields.given} />
                      </span>{" "}
                      <span className="text-ai">{words(at(2, i + 1, 1), base?.given ?? "", criterion.given)},</span>{" "}
                      <span className="text-muted-foreground">
                        <Typed at={at(2, i + 1, 2)} text={s.fields.when} />
                      </span>{" "}
                      <span className="text-ai">{words(at(2, i + 1, 3), base?.when ?? "", criterion.when)},</span>{" "}
                      <span className="text-muted-foreground">
                        <Typed at={at(2, i + 1, 4)} text={s.fields.then} />
                      </span>{" "}
                      <span className="text-ai">{words(at(2, i + 1, 5), base?.then ?? "", criterion.then)}</span>
                    </li>
                  );
                })}
              </ol>
            </section>
            {(["out_of_scope", "dependencies", "open_questions"] as const).map(
              (field, f) =>
                body[field].length > 0 && (
                  <section key={field}>
                    <h4 className="text-xs font-medium text-muted-foreground">
                      <Typed at={at(3 + f, 0)} text={s.fields[field]} />
                    </h4>
                    <ul className="mt-1 list-disc space-y-0.5 pl-5 marker:text-muted-foreground">
                      {body[field].map((item, i) => (
                        <li key={i} className="text-ai">
                          {words(at(3 + f, i + 1), rene[field][i] ?? "", item)}
                        </li>
                      ))}
                    </ul>
                  </section>
                ),
            )}
          </AiBlock>
        )}
        {waiting && !folded && (
          <section className="flex flex-wrap items-center gap-2">
            <h4 className="text-xs font-medium text-muted-foreground">{s.fields.evidence}</h4>
            <FeedbackRefs ids={body.evidence_ids} />
          </section>
        )}

        {waiting && !folded && (
          <AtEnd>
            <Note align="start">
              {c.waiting} {t.chat.storyLines.goesWith(key, body.acceptance_criteria.length)}
            </Note>
          </AtEnd>
        )}
        {decide.isError && <ErrorNote error={decide.error} byStatus={{ 409: s.errors.conflict }} />}
        {remove.isError && <ErrorNote error={remove.error} byStatus={{ 409: s.decision.errors.notDeletable }} />}
        {restore.isError && (
          <ErrorNote error={restore.error} byStatus={{ 404: s.decision.errors.restore, 409: s.decision.errors.restore }} />
        )}
      </ChatCard>
      {/* René's line while the panel edits the story, or while he writes it again: code's words, his voice. */}
      {folded && (
        <VoiceRule className="text-sm leading-relaxed">
          <p role="status">{c.editingLine(key)}</p>
        </VoiceRule>
      )}
      {rewriting && (
        <VoiceRule className="text-sm leading-relaxed">
          <p role="status">{c.rewritingLine(key)}</p>
        </VoiceRule>
      )}
    </>
  );
}
