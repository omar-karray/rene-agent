"use client";

import { useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api";
import type { Ref } from "@/lib/assistant";
import type { Feature, Theme } from "@/lib/product";
import type { SheetView } from "./feedback-sheet";

/*
 * The catalogue the chat and the sheet name things from: a request's title, a theme's name. Read from `GET /features`
 * and `GET /themes` (the same cache keys as the pages that list them), never asked of the model. Each is fetched only
 * once a ref of its kind is on screen.
 */

const CATALOG_STALE_MS = 60_000; // titles change only with a new analysis

export function useFeatures(enabled = true) {
  return useQuery({ queryKey: ["features"], queryFn: api.features, staleTime: CATALOG_STALE_MS, enabled });
}

export function useThemes(enabled = true) {
  return useQuery({ queryKey: ["themes"], queryFn: api.themes, staleTime: CATALOG_STALE_MS, enabled });
}

export function useFeature(id: number | null): { feature: Feature | null; pending: boolean } {
  const features = useFeatures(id !== null);
  return {
    feature: features.data?.find((f) => f.id === id) ?? null,
    pending: features.isPending && id !== null,
  };
}

/** The words for a ref, when the catalogue has them: a request's title, a theme's name; null otherwise. */
export function useRefTitle(ref: Ref | null): string | null {
  const features = useFeatures(ref?.type === "request");
  const themes = useThemes(ref?.type === "theme");
  if (ref?.type === "request") return features.data?.find((f) => f.id === ref.id)?.title ?? null;
  if (ref?.type === "theme") return themes.data?.find((th) => th.id === ref.id)?.label ?? null;
  return null;
}

/** A theme as the sheet shows it: its name and problem (the model's), its quotes, then all its feedback. */
export function themeView(theme: Theme): SheetView {
  return {
    kind: "list",
    title: theme.label,
    description: theme.user_problem,
    filter: { theme: theme.id },
    quotes: theme.quotes,
    by: theme.generated_by,
  };
}
