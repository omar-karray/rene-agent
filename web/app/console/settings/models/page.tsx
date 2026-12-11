import type { Metadata } from "next";
import { Suspense } from "react";
import { Skeleton } from "@/components/ui/skeleton";
import { ModelsSettings } from "./models-settings";

export const metadata: Metadata = { title: "Models · Settings · Console" };

/**
 * Settings → Models: the console kit's catalog page (ADR-121; `components/kit/console/models.tsx`) with René's pieces
 * (`models-settings.tsx`: « used by », the embeddings, his words for a model's scope). The page reads its provider
 * filter from the URL, hence the `Suspense`.
 */
export default function ModelsSettingsPage() {
  return (
    <Suspense fallback={<Skeleton className="h-96 w-full rounded-xl" />}>
      <ModelsSettings />
    </Suspense>
  );
}
