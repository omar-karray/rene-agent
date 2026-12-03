import type { Metadata } from "next";
import { RankingTable } from "./ranking-table";

export const metadata: Metadata = { title: "Priorisation · PO Copilot" };

export default function Page() {
  return <RankingTable />;
}
