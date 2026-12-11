"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ReneMark } from "@/components/kit/rene-mark";
import { Button } from "@/components/ui/button";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { api } from "@/lib/api";
import type { Dictionary } from "@/lib/i18n/fr";
import { BacklogSentence } from "../_components/backlog-key";
import { ErrorNote } from "../_components/error-note";
import { EvidenceLink } from "../_components/evidence-panel";
import { invalidateStory } from "../_components/story-workspace";
import { WorkingNote } from "../_components/working-note";

/**
 * « Une demande »: pick a feature request and have it drafted. `POST /stories/draft` is synchronous (draft, INVEST
 * critique, up to two revisions, estimate: about a minute), so the panel says what runs and how long it has been; the
 * story's page opens with the draft. A request with a draft running or waiting gets that one (one per request).
 */
export function DraftPanel({ initial = null, t }: { initial?: number | null; t: Dictionary }) {
  const s = t.stories;
  const router = useRouter();
  const queryClient = useQueryClient();
  const requests = useQuery({ queryKey: ["requests"], queryFn: api.requests });
  const [picked, setPicked] = useState<string>(initial === null ? "" : String(initial));
  const draft = useMutation({
    mutationFn: api.draftStory,
    onSuccess: (answer) => {
      void invalidateStory(queryClient, answer.story_id);
      router.push(`/stories/${answer.story_id}`);
    },
  });
  const request = requests.data?.find((f) => String(f.id) === picked);

  return (
    <div className="flex min-w-0 flex-col gap-3">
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
          <ReneMark size={16} tone="current" motion={draft.isPending ? "working" : "rest"} />
          {draft.isPending ? s.drafting : s.draft}
        </Button>
      </div>
      {draft.isPending ? <WorkingNote kind="draft" /> : <p className="text-xs text-muted-foreground">{s.draftHint}</p>}
      {draft.isError && (
        <ErrorNote error={draft.error} byStatus={{ 404: s.errors.draftNotFound, 422: s.errors.draftBug }} />
      )}
    </div>
  );
}
