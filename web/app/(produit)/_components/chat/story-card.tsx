"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Check, PencilLine, X } from "lucide-react";
import { useT } from "@/components/locale";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { api } from "@/lib/api";
import { invalidateAfterWrite } from "@/lib/changes";
import { formatKey } from "@/lib/keys";
import { outcomeView, type StoryAction, type StoryOutcome, type StoryView } from "@/lib/product";
import { AiBlock, AiChip } from "../ai";
import { ErrorNote } from "../error-note";
import { FeedbackRefs, PANEL_TRIGGER } from "../feedback-sheet";
import { useOpenRef } from "./refs";

/**
 * A story the chat drafted (`draft_story`), read from `GET /stories/{id}` and shown whole: the PO reads every line
 * before deciding. « Ouvrir dans l'éditeur » comes first (to correct the words): it opens the story in the side panel,
 * beside René's window, as a story key in the chat does; « Valider tel quel » calls the same
 * `POST /stories/{id}/resume` as the editor, the only path to Plane (the graph's interrupt, AGENTS.md rule 4).
 */
export function StoryCard({ storyId }: { storyId: number }) {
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

  if (story.isPending) return <p className="text-xs text-muted-foreground">{t.chat.story.loading}</p>;
  if (story.isError) return <ErrorNote error={story.error} byStatus={{ 404: s.errors.notFound }} />;
  const { story: body, status, waiting, generated_by } = story.data;
  const outcome = decide.data;

  return (
    <article className="flex flex-col gap-3 rounded-lg border bg-background p-3 text-sm">
      <header className="flex flex-wrap items-start justify-between gap-2">
        <h3 className="font-semibold leading-snug" lang="fr">{body.title}</h3>
        <span className="flex items-center gap-1.5">
          <AiChip by={generated_by} />
          <Badge variant={status === "draft" ? "secondary" : "outline"}>{s.statuses[status]}</Badge>
        </span>
      </header>
      <AiBlock className="flex flex-col gap-3">
      <p className="leading-relaxed">
        <span className="text-muted-foreground">{s.fields.as_a}</span> {body.as_a},{" "}
        <span className="text-muted-foreground">{s.fields.i_want}</span> {body.i_want}{" "}
        <span className="text-muted-foreground">{s.fields.so_that}</span> {body.so_that}
      </p>
      <section>
        <h4 className="text-xs font-medium text-muted-foreground">{s.fields.criteria}</h4>
        <ol className="mt-1 list-decimal space-y-1 pl-5">
          {body.acceptance_criteria.map((c, i) => (
            <li key={i}>
              <span className="text-muted-foreground">{s.fields.given}</span> {c.given},{" "}
              <span className="text-muted-foreground">{s.fields.when}</span> {c.when},{" "}
              <span className="text-muted-foreground">{s.fields.then}</span> {c.then}
            </li>
          ))}
        </ol>
      </section>
      {(["out_of_scope", "dependencies", "open_questions"] as const).map(
        (field) =>
          body[field].length > 0 && (
            <section key={field}>
              <h4 className="text-xs font-medium text-muted-foreground">{s.fields[field]}</h4>
              <ul className="mt-1 list-disc space-y-0.5 pl-5">
                {body[field].map((line, i) => (
                  <li key={i}>{line}</li>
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

      {waiting && <p className="rounded-md bg-muted/60 px-2 py-1.5 text-xs">{t.chat.story.waiting}</p>}
      <footer className="flex flex-wrap items-center gap-2">
        {/* The side panel, as a key in the chat opens it (owner, 2026-12-08): no navigation, the chat stays put. */}
        <Button
          size="sm"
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
            <Button size="sm" variant="outline" disabled={decide.isPending} onClick={() => decide.mutate("approve")}>
              <Check aria-hidden />
              {decide.isPending && decide.variables === "approve" ? t.chat.story.approving : t.chat.story.approve}
            </Button>
            <Button size="sm" variant="ghost" disabled={decide.isPending} onClick={() => decide.mutate("reject")}>
              <X aria-hidden />
              {decide.isPending && decide.variables === "reject" ? t.chat.story.rejecting : t.chat.story.reject}
            </Button>
          </>
        )}
      </footer>
      {outcome?.status === "pushed" && (
        <p className="text-xs text-ok">
          {outcome.plane_ref ? s.pushed(outcome.plane_ref) : outcome.plane_issue_id ? s.pushedId(outcome.plane_issue_id) : null}
        </p>
      )}
      {outcome?.status === "rejected" && <p className="text-xs text-muted-foreground">{s.rejected}</p>}
      {decide.isError && <ErrorNote error={decide.error} byStatus={{ 409: s.errors.conflict }} />}
    </article>
  );
}
