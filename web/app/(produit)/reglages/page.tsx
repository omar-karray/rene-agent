import type { Metadata } from "next";
import { ComingSoon } from "../_components/coming-soon";

export const metadata: Metadata = { title: "Réglages · PO Copilot" };

export default function Page() {
  return <ComingSoon screen="reglages" />;
}
