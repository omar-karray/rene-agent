import type { Metadata } from "next";
import { pageTitle } from "@/lib/brand";
import { Settings } from "./settings";

export const metadata: Metadata = { title: pageTitle("Réglages") };

export default function Page() {
  return <Settings />;
}
