"use client";

import Link from "next/link";
import { useT } from "@/components/locale";
import { BRAND } from "@/lib/brand";

/** The header wordmark (ADR-048): the name, and the short line under it in the active locale. Text only, no logo. */
export function Wordmark() {
  const t = useT();
  return (
    <Link
      href="/"
      className="-mx-1.5 flex shrink-0 flex-col gap-0.5 rounded-md px-1.5 py-1 whitespace-nowrap outline-none focus-visible:ring-1 focus-visible:ring-ring/40"
    >
      <span className="text-[15px] leading-none font-semibold tracking-tight">{BRAND.name}</span>
      <span className="text-[11px] leading-none text-muted-foreground">{t.shell.tagline}</span>
    </Link>
  );
}
