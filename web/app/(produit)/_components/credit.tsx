"use client";

import { useT } from "@/components/locale";

/** The footer line of every screen: the product's name and line, and who designed and built it. */
export function Credit() {
  const t = useT();
  return <p>{t.shell.credit}</p>;
}
