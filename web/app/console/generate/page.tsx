import type { Metadata } from "next";
import { GeneratePage } from "./generate-page";

export const metadata: Metadata = { title: "Generate · Console" };

export default function GenerateRoute() {
  return <GeneratePage />;
}
