"use client";

import { useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api";
import type { Ref } from "@/lib/assistant";
import { flux, type BacklogItem } from "@/lib/flux";
import { useRequestDetail, useStories } from "@/lib/objects";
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

/** The words for a ref, when the catalogue has them: a request's title, a theme's name, a work item's title. */
export function useRefTitle(ref: Ref | null): string | null {
  const requests = useRequests(ref?.type === "request");
  const themes = useThemes(ref?.type === "theme");
  const item = useBacklogItem(ref);
  if (ref?.type === "request") return requests.data?.find((f) => f.id === ref.id)?.title ?? null;
  if (ref?.type === "theme") return themes.data?.find((th) => th.id === ref.id)?.label ?? null;
  return item?.title ?? null;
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
