import type { Metadata } from "next";
import { DatasetReview } from "./dataset-review";

export const metadata: Metadata = { title: "Dataset review · Console" };

export default function ReviewPage() {
  return <DatasetReview />;
}
