import type { Metadata } from "next";
import { Settings } from "./settings";

export const metadata: Metadata = { title: "Réglages · PO Copilot" };

export default function Page() {
  return <Settings />;
}
