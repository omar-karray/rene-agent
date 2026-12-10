"use client";

import { SetsPage } from "@/components/bench/sets/sets-page";
import { ReneGenerator } from "../rene/sets/generator";
import { LeadSources } from "../rene/sets/lead-sources";
import { ReneSetDetails } from "../rene/sets/set-details";

/**
 * The Sets page with René's own pieces in their places (ADR-120): his generator and the lead's sources above the list,
 * how one of his sets was made in an unfolded row. The bench's page never names René; this file is where they meet.
 */
export function SetsWithRene() {
  return (
    <SetsPage
      makers={
        <div className="space-y-3">
          <LeadSources />
          <ReneGenerator />
        </div>
      }
      details={(setId) => <ReneSetDetails setId={setId} />}
    />
  );
}
