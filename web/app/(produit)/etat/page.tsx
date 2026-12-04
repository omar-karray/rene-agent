import type { Metadata } from "next";
import { pageTitle } from "@/lib/brand";
import { SystemHealth } from "./system-health";

// Static metadata is prerendered in the default locale; the visible title follows the switch (system-health.tsx).
export const metadata: Metadata = { title: pageTitle("État du système") };

export default function EtatPage() {
  return <SystemHealth />;
}
