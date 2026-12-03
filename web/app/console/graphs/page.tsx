import type { Metadata } from "next";
import { GraphsAndRuns } from "./graphs-runs";

export const metadata: Metadata = { title: "Graphs & runs · Console" };

export default function GraphsPage() {
  return <GraphsAndRuns />;
}
