import { redirect } from "next/navigation";

/**
 * Settings opens where it always did (TC.14): which model each graph calls, now Assignments (ADR-121); Providers and
 * the Models catalog sit beside it.
 */
export default function SettingsPage() {
  redirect("/console/settings/assignments");
}
