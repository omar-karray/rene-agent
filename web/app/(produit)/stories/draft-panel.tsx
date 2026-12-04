"use client";

import { useState } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import { Sparkles } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { api } from "@/lib/api";
import type { Dictionary } from "@/lib/i18n/fr";
import type { StoryOutcome } from "@/lib/product";
import { ErrorNote } from "../_components/error-note";
import { SectionLabel } from "../_components/text";
import { WorkingNote } from "./working-note";

/**
 * « Nouvelle story »: pick a feature request and have it drafted. `POST /stories/draft` is synchronous (draft, INVEST
 * critique, up to two revisions, estimate: about a minute), so the panel says what runs and how long it has been.
 */
export function DraftPanel({
  t,
  onDrafted,
}: {
  t: Dictionary;
  onDrafted: (answer: StoryOutcome, featureRequestId: number) => void;
}) {
  const s = t.stories;
  const features = useQuery({ queryKey: ["features"], queryFn: api.features });
  const [picked, setPicked] = useState<string>("");
  const draft = useMutation({
    mutationFn: api.draftStory,
    onSuccess: (answer, featureRequestId) => onDrafted(answer, featureRequestId),
  });
  const feature = features.data?.find((f) => String(f.id) === picked);

  return (
    <section className="flex min-w-0 flex-col gap-3 rounded-xl border bg-background p-4" aria-labelledby="new-story">
      <SectionLabel id="new-story">{s.newStory}</SectionLabel>
      <label className="flex flex-col gap-1 text-sm">
        <span className="text-muted-foreground">{s.pick}</span>
        <Select value={picked} onValueChange={setPicked} disabled={!features.data || draft.isPending}>
          <SelectTrigger className="w-full">
            <SelectValue placeholder={features.isPending ? t.common.loading : s.pickPlaceholder} />
          </SelectTrigger>
          <SelectContent>
            {features.data?.map((f) => (
              // The stories graph refuses a bug (422): listed, not draftable.
              <SelectItem key={f.id} value={String(f.id)} disabled={f.kind === "bug"}>
                <span lang="fr">{f.title}</span>
                {f.kind === "bug" && <span className="text-muted-foreground"> ({s.bugOption})</span>}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
      </label>
      {features.isError && <ErrorNote error={features.error} />}
      {feature && (
        <p className="text-sm text-muted-foreground">
          <span lang="fr">{feature.description}</span> · {s.evidence(feature.evidence_count)}
          {feature.matched_ref && ` · ${t.ranking.matched(feature.matched_ref)}`}
        </p>
      )}
      <div>
        <Button onClick={() => feature && draft.mutate(feature.id)} disabled={!feature || draft.isPending}>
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
