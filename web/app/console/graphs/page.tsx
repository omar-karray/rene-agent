import { redirect } from "next/navigation";

/** The old « Graphs & runs » address (TC.3): the page is now Runs (TC.6), its graphs in the Graphs tab. */
export default function GraphsPage() {
  redirect("/console/runs?tab=graphs");
}
