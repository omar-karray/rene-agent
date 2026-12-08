"use client";

import { useState } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import { Sparkles } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { api } from "@/lib/api";
import type { Dictionary } from "@/lib/i18n/fr";
import type { StoryOutcome } from "@/lib/product";
import { BacklogSentence } from "../_components/backlog-key";
import { ErrorNote } from "../_components/error-note";
import { EvidenceLink } from "../_components/evidence-panel";
import { SectionLabel } from "../_components/text";
import { WorkingNote } from "./working-note";

/**
 * « Nouvelle story »: pick a feature request and have it drafted. `POST /stories/draft` is synchronous (draft, INVEST
 * critique, up to two revisions, estimate: about a minute), so the panel says what runs and how long it has been.
 */
export function DraftPanel({
  initial = null,
  t,
  onDrafted,
}: {
  /** The request picked on arrival (`?draft=`); the PO still launches the draft. */
  initial?: number | null;
  t: Dictionary;
  onDrafted: (answer: StoryOutcome, requestId: number) => void;
}) {
  const s = t.stories;
  const requests = useQuery({ queryKey: ["requests"], queryFn: api.requests });
  const [picked, setPicked] = useState<string>(initial === null ? "" : String(initial));
  const draft = useMutation({
    mutationFn: api.draftStory,
    onSuccess: (answer, requestId) => onDrafted(answer, requestId),
  });
  const request = requests.data?.find((f) => String(f.id) === picked);

  return (
    <section className="flex min-w-0 flex-col gap-3 rounded-xl border bg-background p-4" aria-labelledby="new-story">
      <SectionLabel id="new-story">{s.newStory}</SectionLabel>
      <label className="flex flex-col gap-1 text-sm">
        <span className="text-muted-foreground">{s.pick}</span>
        <Select value={picked} onValueChange={setPicked} disabled={!requests.data || draft.isPending}>
          <SelectTrigger className="w-full">
            <SelectValue placeholder={requests.isPending ? t.common.loading : s.pickPlaceholder} />
          </SelectTrigger>
          <SelectContent>
            {requests.data?.map((f) => (
              // The stories graph refuses a bug (422): listed, not draftable.
              <SelectItem key={f.id} value={String(f.id)} disabled={f.kind === "bug"}>
                <span lang="fr">{f.title}</span>
                {f.kind === "bug" && <span className="text-muted-foreground"> ({s.bugOption})</span>}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
      </label>
      {requests.isError && <ErrorNote error={requests.error} />}
      {request && (
        <div className="flex flex-col gap-1">
          <p className="text-sm text-muted-foreground">
            <span lang="fr">{request.description}</span>
            {request.matched_ref && (
              <>
                {" · "}
                <BacklogSentence text={t.ranking.matched(request.matched_ref)} refText={request.matched_ref} />
              </>
            )}
          </p>
          <EvidenceLink requestId={request.id} count={request.evidence_count} title={request.title} />
        </div>
      )}
      <div>
        <Button onClick={() => request && draft.mutate(request.id)} disabled={!request || draft.isPending}>
          <Sparkles />
          {draft.isPending ? s.drafting : s.draft}
        </Button>
      </div>
      {draft.isPending ? <WorkingNote kind="draft" /> : <p className="text-xs text-muted-foreground">{s.draftHint}</p>}
      {draft.isError && (
        <ErrorNote error={draft.error} byStatus={{ 404: s.errors.draftNotFound, 422: s.errors.draftBug }} />
      )}
    </section>
  );
}
