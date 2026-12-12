"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Check, PencilLine, X } from "lucide-react";
import { useT } from "@/components/locale";
import { InfoChip } from "@/components/kit/info-chip";
import { ReneSent } from "@/components/kit/rene-mark";
import { Button } from "@/components/ui/button";
import { api } from "@/lib/api";
import { invalidateAfterWrite } from "@/lib/changes";
import { formatKey } from "@/lib/keys";
import { outcomeView, type StoryAction, type StoryOutcome, type StoryView } from "@/lib/product";
import { storyLineText, type StoryLine } from "@/lib/story-lines";
import { AiBlock, AiChip } from "../ai";
import { ErrorNote } from "../error-note";
import { FeedbackRefs, PANEL_TRIGGER } from "../feedback-sheet";
import { useOpenRef } from "./refs";
import { AtEnd, Typed, useTypingHold, useWriting, useWritten } from "./typing";

const at = (...path: number[]) => path.map((n) => String(n).padStart(3, "0")).join(".");

/**
 * A story the chat drafted (`draft_story`), read from `GET /stories/{id}` and shown whole: the PO reads every line
 * before deciding. « Ouvrir dans l'éditeur » comes first (to correct the words): it opens the story in the side panel,
 * beside René's window, as a story key in the chat does; « Valider tel quel » calls the same
 * `POST /stories/{id}/resume` as the editor, the only path to Plane (the graph's interrupt, AGENTS.md rule 4).
 *
 * Rev 2 layer 4b: `line`, the card's line code writes (« La story US-s est prête … », the waiting one handed back with
 * the offer of another), above it; and before the PO's click, what the send carries (L5.6).
 */
export function StoryCard({ storyId, line }: { storyId: number; line?: StoryLine | null }) {
  const t = useT();
  const s = t.stories;
  const queryClient = useQueryClient();
  const openRef = useOpenRef();
  const story = useQuery({ queryKey: ["story", storyId], queryFn: () => api.story(storyId), retry: false });
  const decide = useMutation({
    mutationFn: (action: Extract<StoryAction, "approve" | "reject">) => api.resumeStory(storyId, action),
    onSuccess: (outcome: StoryOutcome) => {
      queryClient.setQueryData<StoryView>(["story", storyId], (view) =>
        view ? outcomeView(outcome, view.request_id) : view,
      );
      void invalidateAfterWrite(queryClient, "story"); // the stories screens, its request, the plan
    },
  });

  // René writes the story in a live turn (typing.tsx): its frame first, its lines in order, its answers once it is whole.
  const writing = useWriting();
  const written = useWritten();
  useTypingHold("000", writing && story.isPending);
  if (story.isPending) {
    if (!writing) return <p className="text-xs text-muted-foreground">{t.chat.story.loading}</p>;
    return (
      <article aria-busy aria-label={t.chat.story.loading} className="flex flex-col gap-3 rounded-lg border bg-background p-3 text-sm">
        <span className="chip-shimmer block h-4 w-3/4 rounded-sm" />
        {[100, 92, 96, 60].map((w) => (
          <span key={w} className="chip-shimmer block h-3.5 rounded-sm" style={{ width: `${w}%` }} />
        ))}
        <span className="chip-shimmer block h-8 w-44 rounded-md" />
      </article>
    );
  }
  if (story.isError) return <ErrorNote error={story.error} byStatus={{ 404: s.errors.notFound }} />;
  const { story: body, status, waiting, generated_by } = story.data;
  const outcome = decide.data;

  return (
    <>
    {line && <p className="text-sm">{storyLineText(line, t.chat.storyLines)}</p>}
    <article className="flex flex-col gap-3 rounded-lg border bg-background p-3 text-sm">
      <header className="flex flex-wrap items-start justify-between gap-2">
        <h3 className="font-semibold leading-snug" lang="fr">
          <Typed at={at(0)} text={body.title} />
        </h3>
        <AtEnd>
          <span className="flex items-center gap-1.5">
            <AiChip by={generated_by} />
            <InfoChip>{s.statuses[status]}</InfoChip>
          </span>
        </AtEnd>
      </header>
      <AiBlock className="flex flex-col gap-3">
      <p className="leading-relaxed">
        <span className="text-muted-foreground">
          <Typed at={at(1, 0)} text={s.fields.as_a} />
        </span>{" "}
        <Typed at={at(1, 1)} text={`${body.as_a},`} />{" "}
        <span className="text-muted-foreground">
          <Typed at={at(1, 2)} text={s.fields.i_want} />
        </span>{" "}
        <Typed at={at(1, 3)} text={body.i_want} />{" "}
        <span className="text-muted-foreground">
          <Typed at={at(1, 4)} text={s.fields.so_that} />
        </span>{" "}
        <Typed at={at(1, 5)} text={body.so_that} />
      </p>
      <section>
        <h4 className="text-xs font-medium text-muted-foreground">
          <Typed at={at(2, 0)} text={s.fields.criteria} />
        </h4>
        <ol className="mt-1 list-decimal space-y-1 pl-5">
          {body.acceptance_criteria.map((c, i) => (
            <li key={i}>
              <span className="text-muted-foreground">
                <Typed at={at(2, i + 1, 0)} text={s.fields.given} />
              </span>{" "}
              <Typed at={at(2, i + 1, 1)} text={`${c.given},`} />{" "}
              <span className="text-muted-foreground">
                <Typed at={at(2, i + 1, 2)} text={s.fields.when} />
              </span>{" "}
              <Typed at={at(2, i + 1, 3)} text={`${c.when},`} />{" "}
              <span className="text-muted-foreground">
                <Typed at={at(2, i + 1, 4)} text={s.fields.then} />
              </span>{" "}
              <Typed at={at(2, i + 1, 5)} text={c.then} />
            </li>
          ))}
        </ol>
      </section>
      {(["out_of_scope", "dependencies", "open_questions"] as const).map(
        (field, f) =>
          body[field].length > 0 && (
            <section key={field}>
              <h4 className="text-xs font-medium text-muted-foreground">
                <Typed at={at(3 + f, 0)} text={s.fields[field]} />
              </h4>
              <ul className="mt-1 list-disc space-y-0.5 pl-5">
                {body[field].map((line, i) => (
                  <li key={i}>
                    <Typed at={at(3 + f, i + 1)} text={line} />
                  </li>
                ))}
              </ul>
            </section>
          ),
      )}
      </AiBlock>
      <section className="flex flex-wrap items-center gap-2">
        <h4 className="text-xs font-medium text-muted-foreground">{s.fields.evidence}</h4>
        <FeedbackRefs ids={body.evidence_ids} />
      </section>

      {waiting && (
        <AtEnd>
          <p className="rounded-md bg-muted/60 px-2 py-1.5 text-xs">
            {t.chat.story.waiting}{" "}
            {t.chat.storyLines.goesWith(formatKey("story", storyId), body.acceptance_criteria.length)}
          </p>
        </AtEnd>
      )}
      <footer className="flex flex-wrap items-center gap-2">
        {/* The side panel, as a key in the chat opens it (owner, 2026-12-08): no navigation, the chat stays put. */}
        <Button
          size="sm"
          disabled={!written}
          onClick={() => openRef({ type: "story", id: storyId })}
          aria-label={t.chat.story.openEditorLabel(formatKey("story", storyId))}
          aria-haspopup="dialog"
          {...{ [PANEL_TRIGGER]: "" }}
        >
          <PencilLine aria-hidden />
          {t.chat.story.openEditor}
        </Button>
        {waiting && (
          <>
            <Button size="sm" variant="outline" disabled={decide.isPending || !written} onClick={() => decide.mutate("approve")}>
              <Check aria-hidden />
              {decide.isPending && decide.variables === "approve" ? t.chat.story.approving : t.chat.story.approve}
            </Button>
            <Button size="sm" variant="ghost" disabled={decide.isPending || !written} onClick={() => decide.mutate("reject")}>
              <X aria-hidden />
              {decide.isPending && decide.variables === "reject" ? t.chat.story.rejecting : t.chat.story.reject}
            </Button>
          </>
        )}
      </footer>
      {outcome?.status === "pushed" && (
        <p className="flex items-center gap-1.5 text-xs text-ok">
          {/* René's four nods once as the story lands in Plane (`extra-sent`) */}
          <ReneSent />
          {outcome.plane_ref ? s.pushed(outcome.plane_ref) : outcome.plane_issue_id ? s.pushedId(outcome.plane_issue_id) : null}
        </p>
      )}
      {outcome?.status === "rejected" && <p className="text-xs text-muted-foreground">{s.rejected}</p>}
      {decide.isError && <ErrorNote error={decide.error} byStatus={{ 409: s.errors.conflict }} />}
    </article>
    </>
  );
}
