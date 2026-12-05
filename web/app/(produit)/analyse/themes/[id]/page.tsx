import type { Metadata } from "next";
import { Suspense } from "react";
import { Skeleton } from "@/components/ui/skeleton";
import { pageTitle } from "@/lib/brand";
import { fr } from "@/lib/i18n/fr";
import { ThemeScreen } from "./theme-screen";

export const metadata: Metadata = { title: pageTitle(fr.objects.theme.title) };

/** Rendered at request time: the shell's René window reads the pathname, unknown before an id arrives (as /demandes/[id]). */
export const instant = false;

/**
 * A theme's page, `/analyse/themes/[id]` (TU.3, moved by TU.7). The id is known only at request time (Cache Components): it is read inside a
 * Suspense boundary, around a static shell.
 */
export default function Page({ params }: PageProps<"/analyse/themes/[id]">) {
  return (
    <Suspense fallback={<Skeleton className="h-96 w-full rounded-xl" />}>
      {params.then(({ id }) => (
        <ThemeScreen key={id} id={id} />
      ))}
    </Suspense>
  );
}
