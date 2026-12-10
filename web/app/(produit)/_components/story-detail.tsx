"use client";

import { useRequestDetail } from "@/lib/objects";
import type { StoryView } from "@/lib/product";
import { ChainBreadcrumb, type ChainStep } from "./chain";
import { StoryWorkspaceById } from "./story-workspace";

/*
 * A story in the side panel (TU.6; whole since TV.1, owner 2026-12-08): the same workspace as its page /stories/[id],
 * its fields stacked to the panel's width, so a story opened from René's chat or a request is read, edited and
 * decided where the PO is. The panel's ↗ opens /stories/{id} in a new tab (feedback-sheet.tsx `pageOf`).
 */
export function StoryPanel({ id }: { id: number }) {
  return <StoryWorkspaceById id={id} compact />;
}

/**
 * The story's breadcrumb on its page: its request's theme, its request, itself (parents only). A deleted story whose
 * request is gone has no parent: itself only.
 */
export function StoryChain({ view }: { view: Pick<StoryView, "request_id" | "story_id"> }) {
  const request = useRequestDetail(view.request_id);
  const theme = request.data?.theme;
  const steps: ChainStep[] = [];
  if (theme) steps.push({ kind: "theme", id: theme.id, label: theme.label });
  if (view.request_id != null) steps.push({ kind: "request", id: view.request_id });
  steps.push({ kind: "story", id: view.story_id });
  return <ChainBreadcrumb steps={steps} current="story" />;
}
