import { redirect } from "next/navigation";

/** Settings opens on its first page, Models (TC.14); Providers sits beside it (TC.21). */
export default function SettingsPage() {
  redirect("/console/settings/models");
}
