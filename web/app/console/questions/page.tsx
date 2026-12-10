import { redirect } from "next/navigation";

/** The old « Assistant workbench » address (TC.15): the bench's sets now (ADR-120), so a saved link still lands. */
export default function QuestionsRoute() {
  redirect("/console/bench/sets");
}
