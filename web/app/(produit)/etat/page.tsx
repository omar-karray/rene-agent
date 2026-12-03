import type { Metadata } from "next";
import { SystemHealth } from "./system-health";

// Static metadata is prerendered in the default locale; the visible title follows the switch (system-health.tsx).
export const metadata: Metadata = { title: "État du système · PO Copilot" };

export default function EtatPage() {
  return <SystemHealth />;
}
