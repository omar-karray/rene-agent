import { redirect } from "next/navigation";

/** Pipeline opens on its first stage, Ingest (TC.23); the menu lists the others. */
export default function PipelinePage() {
  redirect("/console/pipeline/ingest");
}
