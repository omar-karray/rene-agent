import type { Metadata } from "next";
import { Suspense } from "react";
import { SignInPreview } from "@/components/kit/auth/preview";
import { parseView, safeReturnPath } from "@/components/kit/auth/states";

export const metadata: Metadata = { title: "Sign in · kit preview", robots: { index: false } };

const first = (value: string | string[] | undefined) => (Array.isArray(value) ? value[0] : value);

/**
 * The auth kit's sign-in with a placeholder brand, in English (`/kit-preview/sign-in`): the generic screen a new
 * project starts from, outside René's shells. `?state=` and `?rd=` as on René's `/connexion`.
 */
export default function Page({ searchParams }: PageProps<"/kit-preview/sign-in">) {
  return (
    <Suspense fallback={null}>
      {searchParams.then((query) => (
        <div lang="en" className="flex min-h-full flex-1 flex-col">
          <SignInPreview view={parseView(first(query.state))} returnTo={safeReturnPath(first(query.rd))} />
        </div>
      ))}
    </Suspense>
  );
}
