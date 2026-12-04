import type { Metadata } from "next";
import { pageTitle } from "@/lib/brand";
import { FluxScreen } from "./flux-screen";

export const metadata: Metadata = { title: pageTitle("Flux") };

export default function Page() {
  return <FluxScreen />;
}
