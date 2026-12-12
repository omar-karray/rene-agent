"use client";

import { useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { assistantApi, isSection, type KnowledgeSection, type Ref } from "@/lib/assistant";
import { flux, type BacklogItem } from "@/lib/flux";
import { useRequestDetail, useStories } from "@/lib/objects";
import { titleByPo } from "@/lib/written-by";
import type { RequestSummary, Theme } from "@/lib/product";
import type { SheetView } from "./feedback-sheet";

/*
 * The catalogue the chat and the sheet name things from: a request's title, a theme's name. Read from `GET /requests`
 * and `GET /themes` (the same cache keys as the pages that list them), never asked of the model. Each is fetched only
 * once a ref of its kind is on screen.
 */

const CATALOG_STALE_MS = 60_000; // titles change only with a new analysis

export function useRequests(enabled = true) {
  return useQuery({ queryKey: ["requests"], queryFn: api.requests, staleTime: CATALOG_STALE_MS, enabled });
}

export function useThemes(enabled = true) {
  return useQuery({ queryKey: ["themes"], queryFn: api.themes, staleTime: CATALOG_STALE_MS, enabled });
}

/** Plane's work items as Flux reads them (`GET /backlog`, the same cache key); no retry: Plane may be down. */
export function useBacklog(enabled = true) {
  return useQuery({
    queryKey: ["backlog"],
    queryFn: () => flux.backlog(),
    staleTime: CATALOG_STALE_MS,
    retry: false,
    enabled,
  });
}

/** The work item behind a `backlog:17` ref (its sequence id), when the snapshot holds it; null otherwise. */
export function useBacklogItem(ref: Ref | null): BacklogItem | null {
  const backlog = useBacklog(ref?.type === "backlog");
  if (ref?.type !== "backlog") return null;
  return backlog.data?.items.find((item) => item.sequence_id === ref.id) ?? null;
}

/** The cache key of a wiki or docs section: the chip reads it, and opens its `url` from it. */
export const sectionKey = (id: number) => ["knowledge-section", id] as const;

/**
 * The wiki or docs section behind a `wiki:123` / `doc:456` ref (`GET /knowledge/chunks/{id}`), fetched once its chip
 * is on screen; no retry: a section a re-index removed answers 404, and its chip stays a plain label.
 */
export function useKnowledgeSection(ref: Ref | null): KnowledgeSection | null {
  const section = useQuery({
    queryKey: sectionKey(ref?.id ?? 0),
    queryFn: () => assistantApi.section(ref?.id ?? 0),
    staleTime: CATALOG_STALE_MS,
    retry: false,
    enabled: isSection(ref),
  });
  return isSection(ref) ? (section.data ?? null) : null;
}

/** The stories as Stories lists them (`GET /stories`, the same cache key): a story chip's title and status. */
export function useStoryCatalog(enabled = true) {
  return useQuery({ queryKey: ["stories"], queryFn: () => api.stories(), staleTime: CATALOG_STALE_MS, enabled });
}

/**
 * A ref's words from the catalogue and who wrote them. `byRene`: René named or wrote them (a theme's name, a request's
 * or a story's title), so they carry his mark; false when the words are the PO's (lib/written-by.ts: `title_by` « po »,
 * his accepted rename stays his), for what René did not write (a work item's title, a section's heading), and while the
 * catalogue is not loaded: a mark is never guessed. `byPo`: the PO wrote them (`title_by`): the PO's mark.
 */
export type RefName = { title: string | null; byRene: boolean; byPo?: boolean };

export function useRefName(ref: Ref | null): RefName {
  const requests = useRequests(ref?.type === "request");
  const themes = useThemes(ref?.type === "theme");
  const stories = useStoryCatalog(ref?.type === "story");
  const item = useBacklogItem(ref);
  const section = useKnowledgeSection(ref);
  if (ref?.type === "request") {
    const request = requests.data?.find((r) => r.id === ref.id);
    return {
      title: request?.title ?? null,
      byRene: request !== undefined && !titleByPo(request),
      byPo: request !== undefined && titleByPo(request),
    };
  }
  if (ref?.type === "theme") {
    const theme = themes.data?.find((th) => th.id === ref.id);
    return {
      title: theme?.label ?? null,
      byRene: theme !== undefined && !titleByPo(theme),
      byPo: theme !== undefined && titleByPo(theme),
    };
  }
  if (ref?.type === "story") {
    const story = stories.data?.find((s) => s.story_id === ref.id);
    return { title: story?.title ?? null, byRene: story !== undefined };
  }
  if (section) return { title: section.heading, byRene: false };
  return { title: item?.title ?? null, byRene: false };
}

/**
 * The words for a ref, when the catalogue has them: a request's title, a theme's name, a story's title, a work item's
 * title, a wiki or docs section's heading.
 */
export function useRefTitle(ref: Ref | null): string | null {
  return useRefName(ref).title;
}

/** A theme in the side panel (theme-detail.tsx): René's links open it as the theme cards do. */
export function themeView(theme: Theme): SheetView {
  return { kind: "theme", id: theme.id };
}

/**
 * The backlog item René created for a request: once the PO approved one of its stories, it is in the backlog even
 * though the backlog check matched nothing (the request page's rule, request-detail.tsx). The stories list says
 * which story was pushed; the request's detail, fetched only then, gives the item's reference (CAD-185). Shared by the
 * theme badges (Analyse) and the requests' catalogue (Demandes).
 */
export function useCreatedItem(request: RequestSummary | null): { story: number; ref: string | null } | null {
  const asks = request !== null && request.kind !== "bug" && request.matched_ref === null;
  const stories = useStories(asks);
  const pushed = asks ? stories.data?.find((s) => s.request_id === request.id && s.status === "pushed") : undefined;
  const detail = useRequestDetail(pushed ? request?.id ?? null : null);
  if (!pushed) return null;
  const item = detail.data?.stories.find((s) => s.story_id === pushed.story_id)?.plane;
  return { story: pushed.story_id, ref: item?.ref ?? null };
}
