import type { Metadata } from "next";
import { Suspense } from "react";
import { ReneSignIn } from "@/components/auth/rene-sign-in";
import { parseView, safeReturnPath } from "@/components/kit/auth/states";
import { pageTitle } from "@/lib/brand";
import { fr } from "@/lib/i18n/fr";

export const metadata: Metadata = { title: pageTitle(fr.auth.title), robots: { index: false } };

const first = (value: string | string[] | undefined) => (Array.isArray(value) ? value[0] : value);

/**
 * René's sign-in, `/connexion` (ADR-122). `?state=` opens a view (error, locked, loading, expired, signed-out,
 * denied): the gate and the web send people to `expired`, a sign-out to `signed-out`, the others can be opened to be
 * seen; `?rd=` is where the person was going: shown only as a path of this site, sent as it came to the API, which
 * keeps it only when it names one of our addresses. Both are read at request time, inside a Suspense boundary
 * (Cache Components).
 */
export default function Page({ searchParams }: PageProps<"/connexion">) {
  return (
    <Suspense fallback={null}>
      {searchParams.then((query) => (
        <ReneSignIn view={parseView(first(query.state))} returnTo={safeReturnPath(first(query.rd))} rd={first(query.rd) ?? null} />
      ))}
    </Suspense>
  );
}
