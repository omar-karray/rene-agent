import type { Metadata } from "next";
import { Suspense } from "react";
import { Skeleton } from "@/components/ui/skeleton";
import { pageTitle } from "@/lib/brand";
import { fr } from "@/lib/i18n/fr";
import { StoryScreen } from "./story-screen";

export const metadata: Metadata = { title: pageTitle(fr.stories.heading) };

/** Rendered at request time, as a request's page: the id is known only then. */
export const instant = false;

/**
 * A story's page, `/stories/[id]` (TV.1, owner 2026-12-08): the story whole at its own address, like a request's
 * `/demandes/[id]`. The id is read inside a Suspense boundary, around a static shell.
 */
export default function Page({ params }: PageProps<"/stories/[id]">) {
  return (
    <Suspense fallback={<Skeleton className="h-96 w-full rounded-xl" />}>
      {params.then(({ id }) => (
        <StoryScreen key={id} id={id} />
      ))}
    </Suspense>
  );
}
