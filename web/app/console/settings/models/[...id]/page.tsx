import type { Metadata } from "next";
import { Suspense } from "react";
import { Skeleton } from "@/components/ui/skeleton";
import { idFromSegments } from "@/components/kit/console/catalog";
import { ModelDetail } from "@/components/kit/console/model-detail";

export const metadata: Metadata = { title: "Model · Settings · Console" };

/** Rendered at request time: the id is known only then. */
export const instant = false;

/**
 * A catalog model's page (ADR-121): `/console/settings/models/{provider}/{served id}`. A catalog id holds a slash
 * (`provider/served_id`, and a served id may hold more), hence the catch-all: its segments joined back are the id.
 */
export default function Page({ params }: PageProps<"/console/settings/models/[...id]">) {
  return (
    <Suspense fallback={<Skeleton className="h-96 w-full rounded-xl" />}>
      {params.then(({ id }) => {
        const modelId = idFromSegments(id);
        return <ModelDetail key={modelId} id={modelId} />;
      })}
    </Suspense>
  );
}
