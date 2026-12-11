import type { Metadata } from "next";
import { AssignmentsSettings } from "./assignments-settings";

export const metadata: Metadata = { title: "Assignments · Settings · Console" };

export default function AssignmentsSettingsPage() {
  return <AssignmentsSettings />;
}
