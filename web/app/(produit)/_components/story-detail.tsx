"use client";

import { ArrowUpRight } from "lucide-react";
import { useLocale } from "@/components/locale";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { DICTIONARIES } from "@/lib/i18n/locale";
import { useRequestDetail, useStoryDetail } from "@/lib/objects";
import type { StoryView } from "@/lib/product";
import { AiBlock, AiChip } from "./ai";
import { ChainBreadcrumb, type ChainStep } from "./chain";
import { ErrorNote } from "./error-note";
import { PlaneRef } from "./feedback-detail";
import { SheetLink } from "./feedback-sheet";
import { SectionLabel } from "./text";

/*
 * A story in the side panel (TU.6), read-only: its chain, its title and status, its work item in Plane once pushed,
 * the sentence and the acceptance criteria as the model wrote them (or as the PO corrected them), then « Ouvrir dans
 * Stories », the story's page, where the PO edits, approves or rejects. Nothing here writes.
 */

export function StoryPanel({ id }: { id: number }) {
  const locale = useLocale();
  const t = DICTIONARIES[locale];
  const s = t.stories;
  const query = useStoryDetail(id);
  if (query.isPending) return <Skeleton className="h-96 w-full rounded-lg" />;
  if (query.isError) return <ErrorNote error={query.error} byStatus={{ 404: s.errors.notFound }} />;
  const view = query.data;
  const story = view.story;
  const plane = view.plane_issue_id
    ? { id: view.plane_issue_id, ref: view.plane_ref ?? null, url: view.plane_url ?? null }
    : null;
  return (
    <div className="flex flex-col gap-7">
      <div className="flex flex-col gap-4">
        <StoryChain view={view} />
        <header className="flex flex-col gap-2">
          <p className="flex flex-wrap items-center gap-2">
            <Badge variant={view.status === "rejected" ? "destructive" : view.waiting ? "outline" : "secondary"}>
              {s.statuses[view.status]}
            </Badge>
            {view.waiting && <span className="text-xs text-muted-foreground">{t.objects.story.waiting}</span>}
          </p>
          {/* Written by the model (draft_story), French in both locales; its title is the panel's title. */}
          <AiChip by={view.generated_by} showRun className="w-fit" />
        </header>
      </div>

      {plane && (
        <p className="flex flex-wrap items-baseline gap-2 text-sm">
          <span className="text-muted-foreground">{t.objects.story.plane}</span>
          <PlaneRef item={plane} t={t} />
        </p>
      )}

      <section aria-labelledby="panel-story-sentence" className="flex flex-col gap-2">
        <SectionLabel id="panel-story-sentence">{t.objects.story.sentence}</SectionLabel>
        <AiBlock>
          <p className="text-sm leading-relaxed">
            <Lead>{s.fields.as_a}</Lead> {story.as_a}, <Lead>{s.fields.i_want}</Lead> {story.i_want},{" "}
            <Lead>{s.fields.so_that}</Lead> {story.so_that}
          </p>
        </AiBlock>
      </section>

      <section aria-labelledby="panel-story-criteria" className="flex flex-col gap-2">
        <SectionLabel id="panel-story-criteria">{s.fields.criteria}</SectionLabel>
        <ol className="flex flex-col gap-2" lang="fr">
          {story.acceptance_criteria.map((c, i) => (
            <li key={i} className="flex flex-col gap-1 rounded-lg border p-3 text-sm">
              <span className="text-xs font-medium text-muted-foreground">{s.criterion(i + 1)}</span>
              <p>
                <Lead>{s.fields.given}</Lead> {c.given}, <Lead>{s.fields.when}</Lead> {c.when},{" "}
                <Lead>{s.fields.then}</Lead> {c.then}
              </p>
            </li>
          ))}
        </ol>
      </section>

      <Button asChild variant="outline" size="sm" className="w-fit">
        <SheetLink href={`/stories?story=${view.story_id}`}>
          {t.objects.story.openInStories}
          <ArrowUpRight aria-hidden />
        </SheetLink>
      </Button>
    </div>
  );
}

/** A sentence's fixed words (« En tant que », « Étant donné »): the template's, muted beside the model's words. */
function Lead({ children }: { children: string }) {
  return <span className="text-muted-foreground">{children}</span>;
}

/** The story's chain: its request's theme, its request, itself, then its work item once pushed. */
export function StoryChain({ view }: { view: StoryView }) {
  const request = useRequestDetail(view.request_id);
  const theme = request.data?.theme;
  const steps: ChainStep[] = [];
  if (theme) steps.push({ kind: "theme", id: theme.id, label: theme.label });
  steps.push({ kind: "request", id: view.request_id }, { kind: "story", id: view.story_id });
  if (view.plane_issue_id) {
    steps.push({ kind: "plane", item: { id: view.plane_issue_id, ref: view.plane_ref ?? null, url: view.plane_url ?? null } });
  }
  return <ChainBreadcrumb steps={steps} current="story" />;
}
