import type { Metadata } from "next";
import { Suspense } from "react";
import { ReneSignIn } from "@/components/auth/rene-sign-in";
import { parseView, safeReturnPath } from "@/components/kit/auth/states";
import { pageTitle } from "@/lib/brand";
import { fr } from "@/lib/i18n/fr";

export const metadata: Metadata = { title: pageTitle(fr.auth.title), robots: { index: false } };

const first = (value: string | string[] | undefined) => (Array.isArray(value) ? value[0] : value);

/**
 * René's sign-in, `/connexion` (UI only). `?state=` opens a view (error, locked, loading, expired, signed-out,
 * denied) so each can be seen; `?rd=` is where the person was going (Authelia's name for it), kept only as a path of
 * this site. Both are read at request time, inside a Suspense boundary (Cache Components).
 */
export default function Page({ searchParams }: PageProps<"/connexion">) {
  return (
    <Suspense fallback={null}>
      {searchParams.then((query) => (
        <ReneSignIn view={parseView(first(query.state))} returnTo={safeReturnPath(first(query.rd))} />
      ))}
    </Suspense>
  );
}
