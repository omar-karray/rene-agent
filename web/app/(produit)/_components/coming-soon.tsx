"use client";

import Link from "next/link";
import { useT } from "@/components/locale";
import type { ScreenId } from "../_lib/screens";

/** Placeholder for a screen not built yet: says what it will do, nothing more. */
export function ComingSoon({ screen }: { screen: ScreenId }) {
  const t = useT();
  return (
    <div className="mx-auto flex max-w-2xl flex-col gap-4 py-12">
      <p className="text-xs font-medium tracking-wide text-muted-foreground uppercase">{t.comingSoon.eyebrow}</p>
      <h1 className="text-2xl font-semibold tracking-tight">{t.screens[screen].label}</h1>
      <p className="text-muted-foreground">{t.screens[screen].summary}</p>
      <p className="text-sm text-muted-foreground">
        {t.comingSoon.notBuilt}{" "}
        <Link href="/etat" className="font-medium text-foreground underline underline-offset-4">
          {t.comingSoon.seeStatus}
        </Link>
      </p>
    </div>
  );
}
