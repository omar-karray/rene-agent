import type { Metadata } from "next";
import { Suspense } from "react";
import { Skeleton } from "@/components/ui/skeleton";
import { pageTitle } from "@/lib/brand";
import { fr } from "@/lib/i18n/fr";
import { RequestScreen } from "./request-screen";

export const metadata: Metadata = { title: pageTitle(fr.objects.request.title) };

/**
 * Rendered at request time, not prerendered: the shell's René window reads the pathname (its page context), which an
 * unknown id makes request-time data. The page itself fetches nothing on the server, so the wait is the shell's.
 */
export const instant = false;

/** `?lens=` from the Demandes page: the rank shown is the one under that lens; absent, the plain count. */
function lensOf(value: string | string[] | undefined): string | null {
  return typeof value === "string" && value !== "" ? value : null;
}

/**
 * A request's page, `/demandes/[id]` (TU.3): the chain's central object at its own address. The id and the lens are
 * known only at request time (Cache Components): they are read inside a Suspense boundary, around a static shell.
 */
export default function Page({ params, searchParams }: PageProps<"/demandes/[id]">) {
  return (
    <Suspense fallback={<Skeleton className="h-96 w-full rounded-xl" />}>
      {Promise.all([params, searchParams]).then(([{ id }, query]) => (
        <RequestScreen key={id} id={id} lens={lensOf(query.lens)} />
      ))}
    </Suspense>
  );
}
