import { redirect } from "next/navigation";

/** Settings holds one page today (TC.14): its address opens it. */
export default function SettingsPage() {
  redirect("/console/settings/models");
}
